import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import docs_upstream as upstream


class UpstreamTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "official"
        self.repo.mkdir()
        upstream.git(self.repo, "init", "-q")
        upstream.git(self.repo, "config", "user.email", "fixture@example.invalid")
        upstream.git(self.repo, "config", "user.name", "Fixture")
        self.docs = self.root / "dawn/docs"
        self.lockfile = self.root / "lock.json"
        ctx = patch.multiple(upstream, DOCS=self.docs, LOCK=self.lockfile)
        ctx.start()
        self.addCleanup(ctx.stop)

    def commit(self, files):
        for path, data in files.items():
            file = self.repo/path
            if data is None:
                file.unlink()
            else:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(data)
        upstream.git(self.repo, "add", "-A")
        upstream.git(self.repo, "commit", "-qm", "fixture")
        return upstream.git(self.repo, "rev-parse", "HEAD").decode().strip()

    def test_goravel_pair_asset_and_local_fix(self):
        initial = {}
        for lang in ["en", "zh_CN"]:
            initial[f"{lang}/upgrade/v1.18.md"] = "# Upgrade\n\nOld paragraph\n\nMiddle paragraph\n\n[link](#old)\n"
            initial[f"{lang}/upgrade/v1.15.md"] = "# Old upgrade\n\n[Database](../orm/getting-started.md#dsn)\n"
            initial[f"{lang}/prologue/compare-with-laravel.md"] = "# Comparison\n\n| Notifications | <Brand goravel no /> Not yet |\n\n![Diagram](/diagram.png)\n"
            initial[f".vitepress/config/{lang}.ts"] = """{text:'Upgrade',base:'/upgrade/',items:sidebarUpgrade()}
{text:'Prologue',base:'/prologue/',items:sidebarPrologue()}
function sidebarUpgrade() { return [{text:'v1.18',link:'v1.18'}]
}
function sidebarPrologue() { return [{text:'Comparison',link:'compare-with-laravel'}]
}"""
        initial["public/diagram.png"] = "original image"
        base = self.commit(initial)
        for lang, folder in [("en", self.docs/"en/goravel"), ("zh_CN", self.docs/"goravel")]:
            (folder/"upgrade").mkdir(parents=True)
            (folder/"prologue").mkdir()
            (folder/"index.md").write_text(f"# Goravel\n\nGoravel v1.18 {base}\n\n## Upgrade\n")
            (folder.parent/"README.md").write_text("| [Goravel](goravel/index.md) | Goravel v1.18 |\n")
            (folder/"upgrade/v1.18.md").write_text(initial[f"{lang}/upgrade/v1.18.md"].replace("#old", "#local"))
            (folder/"upgrade/v1.15.md").write_text("# Old upgrade\n\n[Database](../database/getting-started.md)\n")
            (folder/"prologue/compare-with-laravel.md").write_text("# Comparison\n\n| Notifications | Not yet |\n\n![Diagram](/goravel-assets/diagram.png)\n")
        old = upstream.files(self.repo, base, "goravel")
        newpage = "# New version\n\n![diagram](/diagram.png)\n"
        one = self.commit({"en/upgrade/v1.19.md": newpage})
        only_en = upstream.files(self.repo, one, "goravel")
        lock = {"goravel": base}
        with self.assertRaisesRegex(ValueError, "缺少对应正文"):
            upstream.sync("goravel", self.repo, base, one, "", old, only_en, upstream.changes(old, only_en), lock, self.root)
        self.assertFalse((self.docs/"en/goravel/upgrade/v1.19.md").exists())
        more = {"zh_CN/upgrade/v1.19.md": newpage.replace("New version", "新版"), "public/diagram.png": "image"}
        for lang in ["en", "zh_CN"]:
            path = f"{lang}/upgrade/v1.18.md"
            more[path] = initial[path].replace("Old paragraph", "New paragraph")
            path = f"{lang}/upgrade/v1.15.md"
            more[path] = initial[path].replace("../orm/getting-started.md#dsn", "../database/getting-started.md#hosted")
            path = f"{lang}/prologue/compare-with-laravel.md"
            more[path] = initial[path].replace("<Brand goravel no /> Not yet", "Supported").replace("![Diagram]", "![Updated diagram]")
        target = self.commit(more)
        tree = upstream.files(self.repo, target, "goravel")
        upstream.sync("goravel", self.repo, base, target, "", old, tree, upstream.changes(old, tree), lock, self.root)
        for folder in [self.docs/"en/goravel", self.docs/"goravel"]:
            self.assertIn("v1.19", (folder/"index.md").read_text())
            self.assertIn("#local", (folder/"upgrade/v1.18.md").read_text())
            self.assertIn("New paragraph", (folder/"upgrade/v1.18.md").read_text())
            self.assertIn("../database/getting-started.md#hosted", (folder/"upgrade/v1.15.md").read_text())
            self.assertIn("/goravel-assets/diagram.png", (folder/"upgrade/v1.19.md").read_text())
            self.assertEqual((folder/"prologue/compare-with-laravel.md").read_text(),
                             "# Comparison\n\n| Notifications | Supported |\n\n![Updated diagram](/goravel-assets/diagram.png)\n")
        self.assertEqual((self.docs/"public/goravel-assets/diagram.png").read_text(), "image")
        self.assertEqual(json.loads(self.lockfile.read_text()), {"goravel": target})

    def test_laravel_release_preview_and_review(self):
        base = self.commit({"docs/test.md": "# Test\n\nTimeout 30s\n",
                            "docs/documentation.md": "- ## Docs\n    - [Test](test.md)\n"})
        upstream.git(self.repo, "tag", "v0.1.1")
        release = self.commit({"docs/test.md": "# Test\n\nTimeout 60s\n"})
        upstream.git(self.repo, "tag", "-am", "release", "v0.2.0")
        dev = self.commit({"docs/dev.md": "# Preview\n"})
        for name in ("laravel-go", "laravel-rust"):
            label = upstream.LARAVEL[name]
            with self.subTest(framework=name):
                mirror = self.root/("mirror-" + name)
                mirror.mkdir()
                target, head, tag = upstream.snapshot(mirror, name, self.repo.as_uri(), base)
                self.assertEqual((target, head, tag), (release, dev, "v0.2.0"))
                for folder in [self.docs/name, self.docs/"en"/name]:
                    folder.mkdir(parents=True)
                    (folder/"test.md").write_text("# Test\n\nTimeout 30s\n")
                    (folder/"index.md").write_text(f"# {label}\n\n{label} version 0.1.1.\n\n## Docs\n")
                    (folder.parent/"README.md").write_text("Laravel Go v0.1.1\nLaravel Rust v0.1.1\n")
                en = self.docs/"en"/name/"test.md"
                old = upstream.files(mirror, base, name)
                tree = upstream.files(mirror, target, name)
                delta = upstream.changes(old, tree)
                lock = {name: {"commit": base, "tag": "v0.1.1", "reviewed": {"test.md": hashlib.sha256(en.read_bytes()).hexdigest()}}}
                self.assertIn("待复核中文", upstream.report_section(name, base, target, delta))
                upstream.sync(name, mirror, base, target, tag, old, tree, delta, lock, self.root)
                self.assertIn(label + " v0.2.0", (self.docs/"README.md").read_text())
                other = "Laravel Rust" if name == "laravel-go" else "Laravel Go"
                self.assertIn(other + " v0.1.1", (self.docs/"README.md").read_text())
                self.assertIn("60s", en.read_text())
                self.assertNotIn("60s", (self.docs/name/"test.md").read_text())
                self.assertFalse((en.parent/"dev.md").exists())
                self.assertNotEqual(lock[name]["reviewed"]["test.md"], hashlib.sha256(en.read_bytes()).hexdigest())
                with patch("sys.argv", ["docs_upstream.py", "review", "test.md", *(["--framework", name] if name != "laravel-go" else [])]):
                    upstream.main()
                self.assertEqual(json.loads(self.lockfile.read_text())[name]["reviewed"]["test.md"], hashlib.sha256(en.read_bytes()).hexdigest())

    def test_php_version_branch(self):
        base = self.commit({"test.md": "# Old", "documentation.md": "- ## Docs\n    - [Test](/docs/{{version}}/test)\n", "readme.md": "# Repo"})
        upstream.git(self.repo, "branch", "-M", "13.x")
        upstream.git(self.repo, "tag", "baseline", base)
        upstream.git(self.repo, "branch", "master", base)
        target = self.commit({"test.md": "# New"})
        upstream.git(self.repo, "checkout", "-q", "master")
        preview = self.commit({"preview.md": "# Preview"})
        upstream.git(self.repo, "checkout", "-q", "13.x")
        mirror = self.root/"php"
        mirror.mkdir()
        self.assertEqual(upstream.snapshot(mirror, "laravel-php", self.repo.as_uri(), base), (target, preview, "13.x"))
        self.assertEqual(upstream.git(mirror, "merge-base", target, preview).decode().strip(), base)
        old = upstream.files(mirror, base, "laravel-php")
        tree = upstream.files(mirror, target, "laravel-php")
        self.assertEqual(set(tree), {"test.md", "documentation.md"})
        delta = upstream.changes(old, tree)
        self.assertIn("docs/laravel-php/test.md", upstream.report_section("laravel-php", base, target, delta))
        for folder in (self.docs/"laravel-php", self.docs/"en/laravel-php"):
            folder.mkdir(parents=True)
            (folder/"index.md").write_text("Laravel PHP 13.x\n")
            (folder.parent/"README.md").write_text("Laravel PHP 13.x\n")
        lock = {"laravel-php": {"tag": "13.x", "commit": base, "reviewed": {}}}
        upstream.sync("laravel-php", mirror, base, target, "13.x", old, tree, delta, lock, self.root)
        self.assertEqual((self.docs/"en/laravel-php/test.md").read_text(), "# New")
        self.assertFalse((self.docs/"laravel-php/test.md").exists())

    def test_laravel_renamed_article_keeps_translation_for_review(self):
        text = "# Requests\n\nText.\n"
        base = self.commit({"docs/request.md": text})
        target = self.commit({"docs/request.md": None, "docs/requests.md": text})
        for lang, article in [("", "# 请求\n"), ("en", text)]:
            folder = self.docs/lang/"laravel-go"
            folder.mkdir(parents=True)
            (folder/"request.md").write_text(article)
            (folder/"index.md").write_text("# Laravel Go\n")
            (folder.parent/"README.md").write_text("")
        old = upstream.files(self.repo, base, "laravel-go")
        tree = upstream.files(self.repo, target, "laravel-go")
        delta = upstream.changes(old, tree)
        moved = upstream.renamed(self.repo, base, target, delta)
        self.assertEqual(moved, {"docs/requests.md": "docs/request.md"})
        self.assertIn("改名", upstream.report_section("laravel-go", base, target, delta, renames=moved))
        lock = {"laravel-go": {"tag": "v0.1.1", "reviewed": {"request.md": "old"}}}
        upstream.sync("laravel-go", self.repo, base, target, "v0.2.0", old, tree, delta, lock, self.root)
        self.assertEqual((self.docs/"laravel-go/requests.md").read_text(), "# 请求\n")
        self.assertFalse((self.docs/"laravel-go/request.md").exists())
        self.assertEqual(lock["laravel-go"]["reviewed"], {})

    def test_conflicting_local_adaptation(self):
        with self.assertRaisesRegex(ValueError, "有冲突"):
            upstream.merge_article(b"local\n", b"old\n", b"upstream\n", self.root, "guide.md")

    def test_reuses_tracking_issue(self):
        issues, writes = [], []
        def api(path, method="GET", data=None):
            if method == "GET":
                return issues
            writes.append(method)
            if method == "POST":
                issues.append(dict(number=8, state="open", **data))
            else:
                self.assertTrue(path.endswith("/8"))
                issues[0].update(data)
        for body in ("", "first", "first", "next", "", "", "again"):
            upstream.publish_issue("fixture/docs", body, api)
        self.assertEqual(writes, ["POST", "PATCH", "PATCH", "PATCH"])
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["state"], "open")
