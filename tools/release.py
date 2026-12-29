"""Prepare a candidate in an isolated checkout. Never push or publish here."""
import hashlib
import re
import sys
from pathlib import Path
from istore import TAG, require, run


def replace(path, old, new):
    path = Path(path)
    text = path.read_text()
    require(old in text, f"missing {old} in {path}")
    path.write_text(text.replace(old, new))


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def stage(tag):
    require(re.fullmatch(TAG, tag), "expected vX.Y.Z-rN")
    version, revision = tag[1:].split("-r")
    mk = Path("openwrt/version.mk")
    current = re.search(r"^version=(.+)$", Path("install-v4.sh").read_text(), re.M)[1]
    old, rev = current.split("-r")
    require((*map(int, version.split(".")), int(revision)) >
            (*map(int, old.split(".")), int(rev)), "version must increase")
    replace(mk, "PKG_VERSION:=" + old, "PKG_VERSION:=" + version)
    replace(mk, "PKG_RELEASE:=" + rev, "PKG_RELEASE:=" + revision)
    for path in ("install.sh", "install-v4.sh", "README.md", "docs/v4-x86-install.md"):
        replace(path, current, tag[1:])


def finish(folder):
    installer = folder / "install.sh"
    old = run("git", "show", "HEAD:install.sh") + "\n"
    replace("README.md", hashlib.sha256(old.encode()).hexdigest(), digest(installer))
    for abi, previous in re.findall(r" target=(\S+); digest=([0-9a-f]{64})", old):
        archive, = folder.glob(f"ikev2-manager-*-{abi}.tar.gz")
        replace("docs/v4-x86-install.md", previous, digest(archive))
    Path("install.sh").write_bytes(installer.read_bytes())


if __name__ == "__main__":
    if sys.argv[1] == "stage":
        stage(sys.argv[2])
    elif sys.argv[1] == "finish":
        finish(Path(sys.argv[2]))
    else:
        raise SystemExit("expected stage or finish")
