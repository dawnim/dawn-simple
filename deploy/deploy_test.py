import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "deploy.sh"

BINARY = '''
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
root = Path(os.environ["DEPLOY_TEST_ROOT"])
with (root / "calls").open("a") as calls:
    print(version, *args, file=calls)

fault = os.environ["DEPLOY_TEST_FAULT"]
if args[:2] == ["dawn:schema", "check"]:
    changes = [{"action": "drop_column", "table": "moments", "name": "title", "risk": True}]
    print(json.dumps({"changes": changes if fault == "schema" else []}))
elif args[0] == "dawn:start":
    selection, action = args[1:3] if len(args) > 2 else (args[1], "start")
    embedding = root / "embedding"
    if action == "start" and selection == "embedding":
        embedding.touch()
    if action == "stop" and selection == "embedding":
        embedding.unlink(missing_ok=True)
    if action == "status" and "--json" in args:
        names = "http,ws,cron,horizon,embedding" if selection == "all" else selection
        running = {"http", "ws", "horizon"} | ({"embedding"} if embedding.exists() else set())
        ready = running - {"horizon"} if version == "new" and (root / "not_ready").exists() else running
        print(json.dumps({"services": [
            {"name": name, "wanted": name in running, "state": "running" if name in ready else "stopped"}
            for name in names.split(",")
        ]}))
    if version == "new" and action == fault:
        sys.exit(42)
    if action == "reload" and fault == "rollback":
        sys.exit(42 if version == "new" else 44)
elif args[0] == "app:support-docs":
    if fault == "index":
        sys.exit(43)
    if fault == "not_ready":
        (root / "not_ready").touch()
'''


@unittest.skipUnless(shutil.which("rsync"), "rsync is required")
class DeployTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="dawn-deploy-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        shutil.copyfile(SCRIPT, self.project / "deploy.sh")
        (self.project / ".env").touch()
        (self.project / "bin").mkdir()
        self.scripts = self.root / "commands"
        self.scripts.mkdir()

        self.assets = ("admin/dist/index.html", "public/docs/index.html", "docs/prismgo/zh_CN/installation.md")
        for name in (*self.assets, "admin/dist/assets/old.js"):
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("old")

        self.old = "#!/usr/bin/env python3\nversion = 'old'\n" + BINARY
        self.new = "#!/usr/bin/env python3\nversion = 'new'\n" + BINARY
        binary = self.project / "bin/dawn-simple"
        binary.write_text(self.old)
        binary.chmod(0o755)
        (self.root / "draft").write_text(self.new)

        self.command("git", '''
case "$1 $2" in
    "rev-parse --verify") echo test-revision ;;
    "worktree add")
        mkdir -p "$4/admin/dist/assets" "$4/public/docs" "$4/docs/prismgo/zh_CN"
        for path in admin/dist/index.html admin/dist/assets/new.js public/docs/index.html docs/prismgo/zh_CN/installation.md; do
            printf new > "$4/$path"
        done
        ;;
esac
''')
        self.command("go", 'cp "$DEPLOY_TEST_ROOT/draft" dawn-simple')
        self.command("runuser", 'shift 3; exec "$@"')
        self.command("install", '''
if [[ $1 == -d ]]; then
    shift 3
    exec mkdir -p "$@"
fi
cp "$5" "$6"
chmod "$4" "$6"
''')
        rsync = shlex.quote(shutil.which("rsync"))
        self.command("rsync", f'''
args=()
for arg in "$@"; do
    if [[ $arg == --delete-delay ]]; then arg=--delete; fi
    args+=("$arg")
done
exec {rsync} "${{args[@]}}"
''')
        self.command("mktemp", '''
if [[ $# == 1 && $1 == -d ]]; then
    mkdir "$DEPLOY_TEST_ROOT/build"
    echo "$DEPLOY_TEST_ROOT/build"
else
    exec /usr/bin/mktemp "$@"
fi
''')
        for name in ("node", "npm", "pnpm", "flock"):
            self.command(name, "true")

    def command(self, name, content):
        path = self.scripts / name
        path.write_text("#!/usr/bin/env bash\nset -e\n" + content)
        path.chmod(0o755)

    def deploy(self, fault=""):
        env = dict(os.environ, PATH=f"{self.scripts}:{os.environ['PATH']}",
                   DEPLOY_TEST_ROOT=str(self.root), DEPLOY_TEST_FAULT=fault)
        result = subprocess.run(["bash", "deploy.sh"], cwd=self.project, env=env,
                                text=True, capture_output=True, timeout=20)
        calls = (self.root / "calls").read_text()
        self.assertFalse((self.project / "bin/.dawn-simple.new").exists())
        if fault != "rollback":
            self.assertEqual(list((self.project / "storage").glob("deploy.??????")), [], result.stderr)
        return result, calls

    def assert_restored(self):
        self.assertEqual((self.project / "bin/dawn-simple").read_text(), self.old)
        for path in (*self.assets, "admin/dist/assets/old.js"):
            self.assertEqual((self.project / path).read_text(), "old")
        self.assertFalse((self.project / "admin/dist/assets/new.js").exists())

    def test_reload_failure_restores_binary_without_restarting_workers(self):
        result, calls = self.deploy("reload")
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assert_restored()
        self.assertIn("old dawn:start http,ws reload", calls)
        self.assertNotIn("restart", calls)

    def test_worker_failure_restores_reloaded_services(self):
        result, calls = self.deploy("restart")
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assert_restored()
        self.assertIn("new dawn:start http,ws reload", calls)
        self.assertIn("old dawn:start http,ws reload", calls)
        self.assertIn("old dawn:start horizon restart", calls)
        self.assertNotIn("cron,horizon restart", calls)

    def test_index_failure_restores_assets_and_stops_new_embedding_service(self):
        result, calls = self.deploy("index")
        self.assertEqual(result.returncode, 43, result.stderr)
        self.assert_restored()
        self.assertIn("new dawn:start embedding stop", calls)
        self.assertIn("old dawn:start horizon restart", calls)
        self.assertFalse((self.root / "embedding").exists())

    def test_failed_rollback_keeps_backup_and_original_exit_status(self):
        result, calls = self.deploy("rollback")
        self.assertEqual(result.returncode, 42)
        self.assert_restored()
        self.assertIn("old dawn:start http,ws reload", calls)
        backup, = (self.project / "storage").glob("deploy.??????")
        self.assertIn(str(backup), result.stderr)
        self.assertEqual((backup / "dawn-simple").read_text(), self.old)

    def test_service_failure_during_index_sync_restores_release(self):
        result, calls = self.deploy("not_ready")
        self.assertNotEqual(result.returncode, 0)
        self.assert_restored()
        self.assertIn("old dawn:start horizon restart", calls)

    def test_destructive_schema_plan_stops_before_install_and_service_changes(self):
        result, calls = self.deploy("schema")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("drop_column", result.stderr)
        self.assert_restored()
        self.assertNotIn("dawn:install", calls)
        self.assertNotIn("dawn:start", calls)

    def test_success_keeps_new_assets_and_previously_stopped_worker(self):
        result, calls = self.deploy()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.project / "bin/dawn-simple").read_text(), self.new)
        for path in self.assets:
            self.assertEqual((self.project / path).read_text(), "new")
        self.assertIn("new dawn:start horizon restart", calls)
        self.assertNotIn("old dawn:start", calls)
        self.assertNotIn("cron,horizon restart", calls)


if __name__ == "__main__":
    unittest.main()
