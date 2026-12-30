"""Produce read-only ImmortalWrt review artifacts from the shared feed."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from istore import CORE, UI, ROOT, SOURCE, TAG, require, run, versions, label

PACKAGES = {"packages": ("net/" + CORE, 2039), "luci": ("applications/" + UI, 757)}


def render(out, ref, archive):
    with tempfile.TemporaryDirectory() as tmp:
        feed = Path(tmp) / "feed"
        run("sh", "tools/export-feed.sh", feed, "istore", cwd=ROOT)
        v = versions(feed / "apps/ikev2-manager")
        require(v[1] == v[2], "ImmortalWrt requires a unified candidate")
        require(ref == label(v) or re.fullmatch("[a-f0-9]{40}", ref), "invalid source ref")
        normal = Path(tmp) / "normal"
        run("sh", "tools/export-feed.sh", normal, cwd=ROOT)
        src = normal / UI / "files"
        for f in src.rglob("*"):
            if f.is_file():
                path = f.relative_to(src)
                require(f.read_bytes() == (feed / "apps/ikev2-manager" / UI / "files" / path).read_bytes(),
                        f"iStore diverged: {path}")
        prefix = "openwrt-ipsec-vpn-manager-" + ref.lstrip("v")
        with tarfile.open(archive) as tar:
            for f in (normal / CORE / "src").iterdir():
                item = tar.getmember(f"{prefix}/src/{f.name}")
                require(item.isfile() and tar.extractfile(item).read() == f.read_bytes(),
                        f"source mismatch: {f}")
        values = dict(VERSION=v[0], REVISION=str(v[1]), TAG=ref, REF=ref.lstrip("v"),
                      HASH=hashlib.sha256(archive.read_bytes()).hexdigest())
        for repo, (path, _) in PACKAGES.items():
            dest = out / repo / path
            dest.mkdir(parents=True)
            recipe = "core" if repo == "packages" else "luci"
            mk = (ROOT / f"openwrt/immortalwrt/{recipe}.mk.in").read_text()
            for k, value in values.items():
                mk = mk.replace("@" + k + "@", value)
            require(not re.search("@[A-Z]+@", mk), "unexpanded placeholder")
            (dest / "Makefile").write_text(mk)
        dest = out / "luci" / PACKAGES["luci"][0]
        shutil.move(str(src / "www"), dest / "htdocs")
        shutil.move(str(src), dest / "root")
        pot = (ROOT / "po/templates/ikev2-manager.pot").read_text()
        (dest / "po/templates").mkdir(parents=True)
        (dest / "po/templates/ikev2-manager.pot").write_text(pot.replace("#: root/www/", "#: htdocs/"))
        return label(v)


def review(out, repo, tag, preview):
    path, number = PACKAGES[repo]
    info = json.loads(run("gh", "api", f"repos/immortalwrt/{repo}/pulls/{number}"))
    require(info["state"] == "open" or info["merged_at"], "PR closed without merge; review manually")
    ref = f"refs/pull/{number}/head" if info["state"] == "open" else "refs/heads/master"
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        def git(*args):
            return run("git", *args, cwd=base)
        git("init", "-q")
        git("fetch", "-q", "--depth=1",
            f"https://github.com/immortalwrt/{repo}.git", ref)
        git("checkout", "-q", "FETCH_HEAD", "--", path)
        require(not any(f.is_symlink() for f in (base / path).rglob("*")), "unexpected link in PR")
        commit = git("rev-parse", "FETCH_HEAD")
        if info["state"] == "open":
            require(commit == info["head"]["sha"], "PR changed during review")
        old = base / path
        mk = (old / "Makefile").read_text()
        version = re.search(r"^PKG_VERSION:=(.+)$", mk, re.M)[1]
        revision = re.search(r"^PKG_RELEASE:=(\d+)$", mk, re.M)[1]
        def key(s):
            return tuple(map(int, re.findall(r"\d+", s)))
        require(key(tag) > key(version + "-r" + revision), f"{repo}: candidate would not upgrade")
        # Overlay only managed files. Leave Weblate and upstream additions untouched.
        shutil.copytree(out / repo / path, old, dirs_exist_ok=True)
        git("add", "--", path)
        git("diff", "--cached", "--check", "FETCH_HEAD")
        patch = out / (repo + ".patch")
        with patch.open("wb") as stream:
            subprocess.run(["git", "diff", "--cached", "--binary", "FETCH_HEAD", "--", path],
                           check=True, stdout=stream, cwd=base)
        git("restore", "--source=FETCH_HEAD", "--staged", "--worktree", "--", path)
        git("apply", "--check", "--index", str(patch))
        (out / (repo + ".md")).write_text(
            f"# {Path(path).name}: update to {tag[1:]}\n\n"
            f"Base: immortalwrt/{repo} {ref} at {commit}\n\n"
            + ("PREVIEW ONLY. Do not submit. Source is a commit archive.\n" if preview else
               f"Source: https://github.com/{SOURCE}/releases/tag/{tag}\n")
            + "\nAI assistance: OpenAI Codex helped implement shared packaging, tests and this draft. "
              "Review and complete the disclosure, device test results and dependency status before submission. "
              "Only the contributor may sign off.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ref")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    ref = args.ref
    preview = not re.fullmatch(TAG, ref)
    if preview:
        require(ref == run("git", "rev-parse", "HEAD"), "expected checkout SHA")
    else:
        release = json.loads(run("gh", "release", "view", ref, "-R", SOURCE,
                                 "--json", "isDraft,isPrerelease,tagName"))
        require(release == dict(isDraft=False, isPrerelease=False, tagName=ref)
                and run("git", "rev-parse", "HEAD") == run("git", "rev-parse", ref+"^{commit}"),
                "expected a published release checkout")
    out = args.output.resolve()
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "src.tar.gz"
        run("curl", "-fsSL", "--retry", "3", f"https://github.com/{SOURCE}/archive/{ref}.tar.gz",
            "-o", archive)
        tag = render(out, ref, archive)
    for name in PACKAGES:
        review(out, name, tag, preview)
