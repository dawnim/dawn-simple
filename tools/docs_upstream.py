"""Detect upstream documentation changes, or import a snapshot into the working tree."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
LOCK = ROOT / "tools/docs-upstream.json"
REPOS = {"goravel": "goravel/docs", "laravel-go": "laravel/go-framework", "laravel-rust": "laravel/rust-framework", "laravel-php": "laravel/docs"}
LARAVEL = {"laravel-go": "Laravel Go", "laravel-rust": "Laravel Rust", "laravel-php": "Laravel PHP"}
# These unlisted Chinese files were a one-line heading and a duplicate privacy page at the original import.
LEGACY = {"the-basics/README.md": "02493f640429c4d67259aac1f38ad2cdee867301",
          "getting-started/privacy.md": "64faacbb2854687a90ceba6a54a0db0051e0dfa1"}
MARKER = "<!-- dawn-upstream-docs -->"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def snapshot(repo, name, source, baseline, ref=None):
    git(repo, "init", "-q")
    git(repo, "remote", "add", "origin", source)
    git(repo, "config", "remote.origin.promisor", "true")
    git(repo, "config", "remote.origin.partialclonefilter", "blob:none")
    refs = [baseline, "HEAD"]
    tag = ""
    if name == "laravel-php":
        branch = git(repo, "ls-remote", "--symref", "origin", "HEAD").decode()
        tag = re.search(r"^ref: refs/heads/(\d+\.x)\s+HEAD$", branch, re.M)[1]
        refs[1] = "refs/heads/master"
        refs.append("refs/heads/" + tag)
    elif name in LARAVEL:
        tags = git(repo, "ls-remote", "--tags", "--refs", "origin", "v*").decode()
        versions = re.findall(r"refs/tags/(v\d+\.\d+\.\d+)$", tags, re.M)
        tag = max(versions, key=lambda v: tuple(map(int, v[1:].split("."))))
        refs.append("refs/tags/" + tag)
    if ref:
        refs.append(ref)
    depth = [] if name == "laravel-php" else ["--depth=1"]
    git(repo, "fetch", "-q", "--no-tags", *depth, "--filter=blob:none", "origin",
        *(f"{r}:refs/check/{i}" for i, r in enumerate(refs)))
    commits = [git(repo, "rev-parse", f"refs/check/{i}^{{commit}}").decode().strip() for i in range(len(refs))]
    return commits[-1], commits[1], tag


def files(repo, rev, name):
    roots = ("en", "zh_CN", ".vitepress/config/en.ts", ".vitepress/config/zh_CN.ts", "public", "LICENSE") if name == "goravel" else ("docs", "LICENSE.md")
    if name == "laravel-php":
        roots = ()
    items = {}
    for row in git(repo, "ls-tree", "-rz", rev, "--", *roots).split(b"\0"):
        if row:
            meta, raw = row.split(b"\t", 1)
            path = raw.decode()
            if name == "laravel-php" and ("/" in path or not path.endswith(".md") or path == "readme.md"):
                continue
            if path.startswith("public/versions/") or path in ("en/index.md", "zh_CN/index.md"):
                continue
            items[path] = meta.split()[2].decode()
    for path, stub in LEGACY.items():
        zh = "zh_CN/" + path
        if "en/" + path not in items and zh in items and (items[zh] == stub or
                (path == "getting-started/privacy.md" and items[zh] == items.get("zh_CN/prologue/privacy.md"))):
            del items[zh]
    return items


def changes(old, new):
    return {p: ("新增" if p not in old else "删除" if p not in new else "修改")
            for p in sorted(old.keys() | new.keys()) if old.get(p) != new.get(p)}


def renamed(repo, base, target, delta):
    if not {"新增", "删除"} <= set(delta.values()):
        return {}
    paths = [p for p in delta if delta[p] in ("新增", "删除")]
    records = iter(git(repo, "diff", "--find-renames", "--name-status", "-z", base, target, "--", *paths).decode().split("\0")[:-1])
    result = {}
    for status in records:
        prev = next(records)
        if status.startswith("R"):
            new = next(records)
            if prev.partition("/")[0] == new.partition("/")[0] or "/" not in prev and "/" not in new:
                result[new] = prev
    return result


def unpaired(tree):
    zh, en = ({p[len(prefix):] for p in tree if p.startswith(prefix) and p.endswith(".md")}
              for prefix in ("zh_CN/", "en/"))
    return sorted(zh ^ en)


def report_section(name, base, target, delta, pairs=(), development=False, renames=None):
    label = LARAVEL.get(name, "Goravel")
    lines = [f"## {label}" + (" 开发分支预告" if development else ""),
             f"[上游差异](https://github.com/{REPOS[name]}/compare/{base}...{target})", ""]
    renames = renames or {}
    for path, change in delta.items():
        if path in renames.values():
            continue
        if path in renames:
            change = f"改名 `{renames[path]}` →"
        action = ""
        if name in LARAVEL and path.endswith(".md") and (path.startswith("docs/") or name == "laravel-php" and path != "license.md"):
            page = "index.md" if path in ("docs/documentation.md", "documentation.md") else path.removeprefix("docs/")
            instruction = "移除对应译文或目录项" if change == "删除" else "待复核中文译文"
            action = f" · {instruction} `docs/{name}/{page}`"
        if name == "goravel" and path.startswith(("en/", "zh_CN/")) and path.endswith(".md"):
            other = ("zh_CN/" if path.startswith("en/") else "en/") + path.split("/", 1)[1]
            if other not in delta:
                action = " · 仅一侧变动，核对另一语言"
        lines.append(f"- {change} `{path}`{action}")
    lines.extend(f"- 缺少中英文对应页 `{p}`，暂缓导入 Goravel" for p in pairs)
    return "\n".join(lines)


def publish_issue(repo, body, api):
    # Filter by author and a hidden marker; closed issues can be reopened and reused.
    page = 1
    while True:
        issues = api(f"/repos/{repo}/issues?state=all&creator=github-actions%5Bbot%5D&per_page=100&page={page}")
        found = next((i for i in issues if "pull_request" not in i and (i["body"] or "").startswith(MARKER)), None)
        if found or len(issues) < 100:
            break
        page += 1
    if body:
        if len(body) > 63000:
            body = body[:63000].rsplit("\n", 1)[0] + "\n…完整清单见本次工作流日志"
        body = MARKER + "\n" + body
        data = {"title": "官方文档更新跟踪 · Goravel / Laravel Go / Laravel Rust / Laravel PHP", "body": body}
        if not found:
            api(f"/repos/{repo}/issues", "POST", data)
        elif found["body"] != body or found["title"] != data["title"] or found["state"] != "open":
            api(f"/repos/{repo}/issues/{found['number']}", "PATCH", {**data, "state": "open"})
    elif found and found["state"] == "open":
        api(f"/repos/{repo}/issues/{found['number']}", "PATCH", {"state": "closed", "body": MARKER + "\n已与跟踪的上游文档同步"})


def github(path, method="GET", data=None):
    req = Request("https://api.github.com" + path, method=method,
                  data=json.dumps(data).encode() if data is not None else None,
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def goravel_index(config, titles):
    # Read the official sidebar as data. Do not execute upstream VitePress code.
    groups = re.findall(r"""text:\s*['"]([^'"]+)['"],\s*base:\s*['"](?:/zh_CN)?/([^/]+)/['"],[^}]*?items:\s*(sidebar\w+)\(\)""", config)
    lines, covered = [], set()
    for label, folder, function in groups:
        section = config.split("function " + function + "()", 1)[1].split("\n}", 1)[0]
        links = re.findall(r"""text:\s*['"]([^'"]+)['"],\s*link:\s*['"]([^'"]+)['"]""", section)
        links = [(title, folder + "/" + slug + ".md") for title, slug in links]
        listed = {p for _, p in links}
        extra = sorted(p for p in titles.keys() - listed if p.startswith(folder + "/"))
        if folder == "upgrade":
            extra.sort(key=lambda p: [int(n) for n in re.findall(r"\d+", p)], reverse=True)
        lines.extend(["## " + label, ""] + [f"- [{title}]({p})" for title, p in links + [(titles[p], p) for p in extra]] + [""])
        covered.update(p for _, p in links)
        covered.update(extra)
    if covered != set(titles) or not groups:
        raise ValueError("上游导航与正文不匹配，请检查 Goravel 的侧栏格式")
    return "\n".join(lines)


def merge_article(current, old, new, work, path):
    if current == old or current == new:
        return new
    if old == new:
        return current
    for key, content in (("current", current), ("base", old), ("upstream", new)):
        (work / key).write_bytes(content)
    merged = subprocess.run(["git", "merge-file", "-p", "current", "base", "upstream"], cwd=work, stdout=subprocess.PIPE)
    if merged.returncode:
        raise ValueError(f"{path} 与站内适配有冲突；请在本地对照上游差异合并后重试")
    return merged.stdout


def adapt_goravel_article(content, path, tree, assets):
    text = content.decode()
    if path.endswith("/compare-with-laravel.md"):
        text = re.sub(r"<Brand [^>]+/> ?", "", text)
    if path.endswith("/upgrade/v1.15.md"):
        # Match Dawn's original repair of the broken DSN link in both languages.
        text = text.replace("](../orm/getting-started.md#dsn)", "](../database/getting-started.md)")

    def asset(match):
        lead, rel = match.groups()
        if "public/" + rel not in tree:
            return match[0]
        assets.add(rel)
        return lead + "/goravel-assets/" + rel

    return re.sub(r'(src="|!\[[^\]]*\]\()/([^"\s)]+)', asset, text).encode()


def sync(name, repo, base, target, tag, old, tree, delta, lock, work):
    # Prepare every changed file before writing. A missing translation or merge conflict stops the whole import.
    if name == "goravel" and (missing := unpaired(tree)):
        raise ValueError("缺少对应正文：" + ", ".join(missing))
    renames = renamed(repo, base, target, delta)
    edits = {}
    asset_root = DOCS / "public/goravel-assets"
    assets = set()
    source_prefix = "" if name == "laravel-php" else "docs/"
    catalog_path = source_prefix + "documentation.md"
    for path in delta:
        if path.startswith((".vitepress/", "public/")) or path == catalog_path:
            continue
        if path in ("LICENSE", "LICENSE.md", "license.md"):
            if path not in tree:
                raise ValueError("上游许可证已移除，请核对新的授权文件")
            dests = [DOCS / "public/licenses" / (name + ".txt")]
        else:
            lang, rel = ("en", path) if name == "laravel-php" else path.split("/", 1)
            dests = [DOCS / ("en" if lang in ("en", "docs") else "") / name / rel]
            if name in LARAVEL and (not rel.endswith(".md") or path not in tree):
                dests.append(DOCS / name / rel)
        previous = renames.get(path, path)
        if previous != path and name in LARAVEL and path.endswith(".md"):
            zh = DOCS/name/path.removeprefix("docs/")
            old_zh = DOCS/name/previous.removeprefix("docs/")
            if old_zh.is_file() and not zh.exists():
                edits[zh] = old_zh.read_bytes()
        for dest in dests:
            if path not in tree:
                edits[dest] = None
                continue
            new = git(repo, "show", target + ":" + path)
            local = dest
            if previous != path and not local.exists():
                local = dest.parent / Path(previous).name if name == "laravel-php" else (DOCS / ("en" if previous.startswith(("docs/", "en/")) else "") / name / previous.split("/", 1)[1])
            goravel_article = name == "goravel" and dest.suffix == ".md"
            # Merge the same site-ready Markdown on all three sides.
            if goravel_article:
                new = adapt_goravel_article(new, path, tree, assets)
            if local.is_file() and local.read_bytes() != new and dest.suffix == ".md":
                if previous not in old:
                    raise ValueError(f"新增的上游文件与本地文件重名：{dest}")
                original = git(repo, "show", base + ":" + previous)
                if goravel_article:
                    original = adapt_goravel_article(original, previous, old, set())
                new = merge_article(local.read_bytes(), original, new, work, path)
            edits[dest] = new
    if name == "goravel":
        for p in asset_root.rglob("*"):
            if p.is_file() and "public/" + p.relative_to(asset_root).as_posix() in delta:
                assets.add(p.relative_to(asset_root).as_posix())
        for rel in assets:
            path = "public/" + rel
            edits[asset_root / rel] = git(repo, "show", target + ":" + path) if path in tree else None
        for lang, root in (("zh_CN", DOCS/name), ("en", DOCS/"en"/name)):
            titles = {}
            for p in tree:
                if p.startswith(lang + "/") and p.endswith(".md"):
                    rel = p.split("/", 1)[1]
                    dest = root / rel
                    content = edits[dest] if dest in edits else dest.read_bytes()
                    titles[rel] = re.search(r"^# (.+)", content.decode(), re.M)[1].strip()
            config = git(repo, "show", f"{target}:.vitepress/config/{lang}.ts").decode()
            index = root / "index.md"
            intro = index.read_text().split("\n## ", 1)[0].replace(base, target)
            versions = re.findall(r"^upgrade/(v\d+\.\d+)\.md$", "\n".join(titles), re.M)
            version = max(versions, key=lambda v: tuple(map(int, v[1:].split("."))))
            intro = re.sub(r"Goravel v\d+\.\d+", "Goravel " + version, intro)
            catalog = root.parent / "README.md"
            edits[catalog] = re.sub(r"(?m)^(\| \[Goravel\].*?)v\d+\.\d+", r"\g<1>" + version, catalog.read_text()).encode()
            edits[index] = (intro + "\n" + goravel_index(config, titles)).encode()
        lock[name] = target
    else:
        old_tag = lock[name]["tag"]
        for prefix in ("", "en"):
            for dest in (DOCS/prefix/name/"index.md", DOCS/prefix/"README.md"):
                s = dest.read_text()
                edits[dest] = "\n".join(line.replace(old_tag, tag).replace(base, target).replace("version " + old_tag.removeprefix("v"), "version " + tag.removeprefix("v"))
                                        if LARAVEL[name] in line or REPOS[name] in line else line
                                        for line in s.split("\n")).encode()
        if catalog_path in delta:
            index = DOCS/"en"/name/"index.md"
            intro = edits[index].decode().split("\n## ", 1)[0]
            lines = []
            for line in git(repo, "show", target + ":" + catalog_path).decode().splitlines():
                if line.startswith("- ## "):
                    lines.extend(["", line[2:], "", "| Guide |", "|---|"])
                elif line.strip().startswith("- ["):
                    link = re.sub(r"/docs/\{\{version\}\}/([\w-]+)", r"\1.md", line.strip()[2:])
                    lines.append("| " + link + " |")
            edits[index] = (intro + "\n".join(lines) + "\n").encode()
        lock[name].update(tag=tag, commit=target)
        for path in list(lock[name]["reviewed"]):
            if path != "index.md" and source_prefix + path not in tree:
                del lock[name]["reviewed"][path]
    for dest, data in edits.items():
        if data is None:
            dest.unlink(missing_ok=True)
        elif not dest.exists() or dest.read_bytes() != data:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    write_lock(lock)


def write_lock(lock):
    LOCK.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check")
    check.add_argument("--issue", action="store_true")
    apply = sub.add_parser("sync")
    apply.add_argument("name", choices=REPOS)
    apply.add_argument("--ref", help="Goravel snapshot from the detection report")
    review = sub.add_parser("review")
    review.add_argument("--framework", choices=LARAVEL, default="laravel-go")
    review.add_argument("pages", nargs="+", help="Reviewed Laravel article paths, e.g. validation.md")
    args = parser.parse_args()
    lock = json.loads(LOCK.read_text())
    if args.cmd == "review":
        name = args.framework
        root = DOCS / "en" / name
        for page in args.pages:
            if page not in {p.relative_to(root).as_posix() for p in root.rglob("*.md")} or not (DOCS/name/page).is_file():
                parser.error(f"需要已配对的 {LARAVEL[name]} 文章：{page}")
            lock[name]["reviewed"][page] = hashlib.sha256((root/page).read_bytes()).hexdigest()
        write_lock(lock)
        return
    sections = []
    if args.cmd == "check":
        for name, label in LARAVEL.items():
            english = DOCS / "en" / name
            pending = []
            for p in sorted(english.rglob("*.md")):
                page = p.relative_to(english).as_posix()
                if (lock[name]["reviewed"].get(page) != hashlib.sha256(p.read_bytes()).hexdigest()
                        or not (DOCS / name / page).is_file()):
                    pending.append(page)
            if pending:
                sections.append(f"## 已导入、待复核的 {label} 译文\n" + "\n".join("- `" + p + "`" for p in pending))
    for name in REPOS if args.cmd == "check" else [args.name]:
        base = lock[name] if name == "goravel" else lock[name]["commit"]
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            ref = getattr(args, "ref", None)
            if ref and (name != "goravel" or not re.fullmatch("[0-9a-f]{40}", ref)):
                parser.error("--ref 只接受 Goravel 提交 SHA")
            target, head, tag = snapshot(repo, name, "https://github.com/" + REPOS[name] + ".git", base, ref)
            old = files(repo, base, name)
            tree = files(repo, target, name)
            delta = changes(old, tree)
            if name == "goravel":
                # New article images are collected when importing the article. Unused branding images do not trigger a release.
                delta = {p: status for p, status in delta.items()
                         if not p.startswith("public/") or (DOCS / "public/goravel-assets" / p.removeprefix("public/")).is_file()}
            if delta or (name in LARAVEL and tag != lock[name]["tag"]):
                report = report_section(name, base, target, delta, unpaired(tree) if name == "goravel" else (),
                                        renames=renamed(repo, base, target, delta))
                if name in LARAVEL:
                    report += f"\n\n目标发布版本 `{tag}`"
                sections.append(report)
                if args.cmd == "sync":
                    sync(name, repo, base, target, tag, old, tree, delta, lock, repo)
                elif name == "goravel" and not unpaired(tree) and os.getenv("GITHUB_OUTPUT"):
                    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
                        print("goravel=" + target, file=out)
            if args.cmd == "check" and name in LARAVEL and head != target:
                # The PHP preview can be hundreds of stable commits behind the release.
                start = git(repo, "merge-base", target, head).decode().strip() if name == "laravel-php" else target
                dev = changes(files(repo, start, name), files(repo, head, name))
                if dev:
                    sections.append(report_section(name, start, head, dev, development=True, renames=renamed(repo, start, head, dev)))
    body = "\n\n".join(sections)
    print(body or "上游文档无变化")
    if args.cmd == "check" and args.issue:
        repository = os.environ["GITHUB_REPOSITORY"]
        if body:
            body += f"\n\n[检测日志和 Goravel 同步补丁](https://github.com/{repository}/actions/workflows/upstream-docs.yml)"
        publish_issue(repository, body, github)


if __name__ == "__main__":
    main()
