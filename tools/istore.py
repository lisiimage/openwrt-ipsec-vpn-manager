"""Check package versions and prepare a local iStore App Hub update."""
# SPDX-License-Identifier: MIT
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "lisiimage/openwrt-ipsec-vpn-manager"
HUB = "istoreos/istoreos-app-hub"
APP = Path("apps/ikev2-manager")
CORE, UI, META = "ikev2-manager-core", "luci-app-ikev2-manager", "app-meta-ikev2-manager"
NUM = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{NUM}\.{NUM}\.{NUM}"
TAG = rf"v{VERSION}-r[1-9][0-9]*"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def field(path, name, pattern, sep=":="):
    lines = [s.strip() for s in path.read_text().splitlines()
             if re.match(rf"^\s*{name}\s*[:?+!]*=", s)]
    require(len(lines) == 1 and re.fullmatch(name + sep + pattern, lines[0]),
            f"{path}: invalid or duplicate {name}, expected {pattern}")
    return lines[0].split("=", 1)[1]


def versions(app, upstream=False):
    values = []
    for pkg in (CORE, UI, META):
        mk = app / pkg / "Makefile"
        recipe = mk.read_text()
        version = mk.parent / "version.mk"
        require(recipe.splitlines().count("include ./version.mk") == 1 and
                not re.search(r"(?m)^\s*PKG_VERSION\s*[:?+!]*=", recipe), f"{pkg}: version override")
        v = field(version, "PKG_VERSION", VERSION)
        r = field(version, "PKG_RELEASE", "[1-9][0-9]*")
        if pkg == META:
            r = field(mk, "PKG_RELEASE", "[1-9][0-9]*")
            require(recipe.index("include ./version.mk") < recipe.index("PKG_RELEASE:="),
                    "meta release overridden by include")
            field(mk, "META_DEPENDS", re.escape("+" + UI))
        else:
            require(not re.search(r"(?m)^\s*PKG_RELEASE\s*[:?+!]*=", recipe), f"{pkg}: release override")
            if pkg == UI:
                field(mk, "EXTRA_DEPENDS", re.escape(CORE + " (=$(PKG_VERSION)-r$(PKG_RELEASE))"))
        values.append((v, int(r)))
    # App Hub independently patched core and meta after v4.0.0-r3.
    if upstream and values == [("4.0.0", 5), ("4.0.0", 3), ("4.0.0", 6)]:
        return ("4.0.0", 5, 6)
    require(values[0] == values[1] and values[0][0] == values[2][0],
            f"inconsistent package versions: {values}")
    return (*values[0], values[2][1])


def label(v):
    return f"v{v[0]}-r{v[1]}"


def upgrade(old, new):
    def key(v):
        return (*map(int, v[0].split(".")), v[1])
    require(key(new) > key(old), f"{label(new)} must exceed App Hub {label(old)}")
    require(new[1] == new[2], "revisions must match")
    require(new[2] == old[2] + 1, f"expected unified PKG_RELEASE:={old[2]+1}, got {new[2]}")


def check(root, out, tag=None):
    run("sh", "tools/export-feed.sh", out, "istore", cwd=root)
    v = versions(out / APP)
    expected = label(v)
    require(tag is None or tag == expected, f"expected tag {expected}, got {tag}")
    for script in ("install.sh", "install-v4.sh"):
        field(root / script, "version", re.escape(expected[1:]), "=")
    field(root / "install.sh", "release", re.escape(expected), "=")
    config = root / "openwrt/version.mk"
    field(config, "PKG_VERSION", re.escape(v[0]))
    field(config, "PKG_RELEASE", str(v[1]))
    require(v[2] == (4 if expected == "v4.0.0-r3" else v[1]), "meta release mismatch")
    require("ISTORE_RELEASE" not in config.read_text(), "use PKG_RELEASE only")
    print(f"core / LuCI {expected}, app-meta v{v[0]}-r{v[2]}")
    return v


def clone(repo, ref, dest):
    run("git", "clone", "-q", "--depth=1", "--branch", ref,
        f"https://github.com/{repo}.git", dest)


def preserve_compat(feed, hub):
    # App Hub commits 22d0b2e9 and de3ebdc9 support older OpenWrt SDKs.
    # Keep those fixes on later releases until the source trees converge.
    for name, base, patched in (
        ("crypto.c", "e3d0ad69e23f985b63847fdf6f9c16f43408522017a8f8c08de2a04956dc5f87",
         "e4ae454ca6bfcc001d86aef3231d452c97b90b6e9ce0696a0c8e25a5c60732e2"),
        ("ppp-disconnect.c", "64cbf050b495d6b85ca1c1ed2f7bfda322003194bcfa63cd87aa47293a3e9fef",
         "dc2e3c91a94c5d09fcb4ef1e63e4fef8942b68859afa0de6cba7c3bfe1a63ecf"),
    ):
        rel = APP / CORE / "src" / name
        local, remote = feed / rel, hub / rel
        if local.read_bytes() == remote.read_bytes():
            continue
        if hashlib.sha256(remote.read_bytes()).hexdigest() == patched:
            require(hashlib.sha256(local.read_bytes()).hexdigest() == base,
                    f"merge App Hub compatibility fixes manually in {name}")
            shutil.copyfile(remote, local)
        elif hashlib.sha256(local.read_bytes()).hexdigest() == base:
            raise ValueError(f"unexpected upstream change in {name}")


def prepare(args, tmp, hub):
    tag = args.tag
    require(re.fullmatch(TAG, tag), "expected stable tag vX.Y.Z-rN")
    require(not args.output.exists() and not args.output.is_symlink(), "output already exists")
    require(args.tests.strip(), "provide actual test results")
    release = json.loads(run("gh", "release", "view", tag, "-R", SOURCE,
                             "--json", "tagName,isDraft,isPrerelease,url,body"))
    require(release["tagName"] == tag and not release["isDraft"] and not release["isPrerelease"],
            "only published stable releases are eligible")
    src = tmp / "source"
    clone(SOURCE, tag, src)
    require(run("git", "rev-parse", "HEAD", cwd=src) ==
            run("git", "rev-parse", f"refs/tags/{tag}^{{commit}}", cwd=src), "tag mismatch")
    new = check(src, tmp / "feed", tag)
    old = versions(hub / APP, upstream=True)
    upgrade(old, new)
    preserve_compat(tmp / "feed", hub)
    branch = "update/ikev2-manager-" + tag
    run("git", "switch", "-c", branch, cwd=hub)
    for pkg in (CORE, UI, META):
        dest = hub / APP / pkg
        require(dest.resolve() == dest, f"unexpected symlink: {dest}")
        shutil.rmtree(dest)
        shutil.copytree(tmp / "feed" / APP / pkg, dest, symlinks=True)
    run("git", "add", "-A", "--", APP, cwd=hub)
    run("git", "diff", "--cached", "--check", cwd=hub)
    stat = run("git", "diff", "--cached", "--stat", cwd=hub)
    require(stat, "no staged changes")
    title = f"ikev2-manager: update to {tag}"
    notes = release["body"].strip() or "详见 Release 链接。"
    draft = f"""## 更新说明

{label(old)} → [{tag}]({release['url']})，元包 {old[0]}-r{old[2]} → {new[0]}-r{new[2]}。

{notes}

## 测试

{args.tests.strip()}

已检查三包版本、依赖、安装脚本和暂存区差异格式。
"""
    args.output.mkdir(parents=True)
    (args.output / "PR.md").write_text(draft)
    (args.output / "title.txt").write_text(title + "\n")
    shutil.move(str(hub), str(args.output / "hub"))
    print(stat)
    print(f"Local branch {branch} staged in {args.output}/hub. Review PR.md before submission.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    local = subs.add_parser("check")
    local.add_argument("--upstream", action="store_true", help="require an upgrade over App Hub main")
    pr = subs.add_parser("prepare")
    pr.add_argument("tag")
    pr.add_argument("output", type=Path)
    pr.add_argument("--tests", required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder).resolve()
        hub = tmp / "hub"
        if args.action == "check":
            new = check(ROOT, tmp / "feed")
            if not args.upstream:
                return
        clone(HUB, "main", hub)
        if args.action == "prepare":
            prepare(args, tmp, hub)
        else:
            upgrade(versions(hub / APP, upstream=True), new)
            preserve_compat(tmp / "feed", hub)
            print("App Hub upgrade OK")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"iStore: {exc}")
