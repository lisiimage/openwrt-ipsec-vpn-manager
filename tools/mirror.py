"""Publish only verified release archives, then atomically advance the signed entry."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "lisiimage/openwrt-ipsec-vpn-manager"
REGISTRY = "https://gitlab.com/api/v4/projects/90975197/packages/generic/ikevpn"
REMOTE = "ssh://git@altssh.gitlab.com:443/lisiimage/ikevpn.git"
TARGETS = {"aarch64_cortex-a72", "aarch64_generic", "arm_cortex-a15_neon-vfpv4",
           "mipsel_24kc", "x86_64"}


def run(*args, **kwargs):
    return subprocess.check_output(args, **kwargs)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def latest():
    info = json.loads(run("gh", "api", f"repos/{PROJECT}/releases/latest"))
    require(not info["draft"] and not info["prerelease"], "unpublished release")
    return info


def validate(folder, info, installer):
    tag = info["tag_name"]
    require(re.fullmatch(r"v\d+\.\d+\.\d+-r\d+", tag), "unexpected tag")
    version = tag[1:]
    require(f"version={version}" in installer.splitlines() and
            f"release={tag}" in installer.splitlines(), "stale installer")
    pairs = re.findall(r" target=(\S+); digest=([0-9a-f]{64}) ", installer)
    require(len(pairs) == len(TARGETS) and set(dict(pairs)) == TARGETS, "ABI mismatch")
    assets = {a["name"]: a["digest"] for a in info["assets"]}
    sums = (folder / "SHA256SUMS").read_bytes()
    require(assets.get("SHA256SUMS") == "sha256:" + sha(sums), "bad release checksum list")
    files = {}
    for abi, digest in pairs:
        name = f"ikev2-manager-{version}-{abi}.tar.gz"
        data = (folder / name).read_bytes()
        require(sha(data) == digest and assets.get(name) == "sha256:" + digest and
                f"{digest}  {name}" in sums.decode().splitlines(), name)
        files[name] = data
    require({n for n in assets if n.endswith(".tar.gz")} == set(files), "unexpected archive")
    return files


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def sync(url, data, token):
    # A PUT may have succeeded even if the response was lost.
    for attempt in range(4):
        try:
            current = fetch(url)
            if current is not None:
                require(data == current, "existing package conflict: " + url)
                print("Verified", url, len(data), sha(data), flush=True)
                return
            if attempt == 3:
                raise ValueError("package unavailable: " + url)
            request = urllib.request.Request(url, data, {"Deploy-Token": token,
                                               "Content-Type": "application/octet-stream"}, method="PUT")
            with urllib.request.build_opener(NoRedirect).open(request, timeout=60) as response:
                require(response.status == 201, "upload failed")
        except (OSError, urllib.error.URLError) as exc:
            if attempt == 3 or isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403):
                raise
        time.sleep(2 ** attempt)


def envelope(key, bootstrap, data):
    # OpenWrt usign Ed25519 packet: algorithm + key ID + detached signature.
    pub = base64.b64decode(bootstrap.split(b"untrusted comment: ikevpn release key\n")[1].splitlines()[0],
                           validate=True)
    der = run("openssl", "pkey", "-in", key, "-pubout", "-outform", "DER")
    require(len(pub) == 42 and pub[:2] == b"Ed" and pub[10:] == der[-32:], "wrong signing key")
    message = key.parent / "message"
    message.write_bytes(data)
    sig = run("openssl", "pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", message)
    signature = key.parent / "signature"
    signature.write_bytes(sig)
    run("openssl", "pkeyutl", "-verify", "-rawin", "-inkey", key,
        "-in", message, "-sigfile", signature)
    return b"untrusted comment: ikevpn\n" + base64.b64encode(pub[:10] + sig) + b"\n" + data


def publish(work, tag, installer):
    repo = work / "mirror"
    ssh = work / "deploy"
    key = work / "sign"
    for path, secret in [(ssh, "GITLAB_MIRROR_KEY"), (key, "IKEVPN_SIGNING_KEY")]:
        path.write_text(os.environ.pop(secret).strip() + "\n")
        path.chmod(0o600)
    os.environ["GIT_SSH_COMMAND"] = (
        f"ssh -i '{ssh}' -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes "
        f"-o UserKnownHostsFile='{ROOT / 'tools/gitlab_known_hosts'}'")
    run("git", "clone", "--depth=1", REMOTE, repo)
    bootstrap = (ROOT / "tools/bootstrap.sh").read_bytes()
    for name in ("install.sh", "installer.signed"):
        require(not (repo / name).is_symlink(), "unexpected mirror symlink")
    (repo / "install.sh").write_bytes(bootstrap)
    (repo / "installer.signed").write_bytes(envelope(key, bootstrap, installer))
    run("git", "add", "install.sh", "installer.signed", cwd=repo)
    if run("git", "diff", "--cached", "--name-only", cwd=repo):
        require(latest()["tag_name"] == tag, "newer release detected")
        head = run("gh", "api", f"repos/{PROJECT}/commits/main", "--jq", ".sha").strip()
        require(head == run("git", "rev-parse", "HEAD", cwd=ROOT).strip(), "main advanced")
        run("git", "-c", "user.name=ikevpn mirror", "-c", "user.email=mirror@users.noreply.github.com",
            "commit", "-m", f"Sync {tag} {sha(installer)[:12]}", cwd=repo)
        run("git", "push", "origin", "HEAD:main", cwd=repo)
    for name in ("install.sh", "installer.signed"):
        for delay in (0, 5, 15, 30, 60):
            time.sleep(delay)
            if fetch("https://gitlab.com/lisiimage/ikevpn/-/raw/main/" + name) == (repo / name).read_bytes():
                break
        else:
            raise ValueError("raw mirror stale: " + name)


def main():
    os.umask(0o077)
    token = os.environ.pop("GITLAB_PACKAGE_TOKEN").strip()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        info = latest()
        tag = info["tag_name"]
        require(re.fullmatch(r"v\d+\.\d+\.\d+-r\d+", tag), "bad release tag")
        run("gh", "release", "download", tag, "-R", PROJECT, "-D", work,
            "-p", "*.tar.gz", "-p", "SHA256SUMS")
        source = (ROOT / "install.sh").read_bytes()
        files = validate(work, info, source.decode())
        (work / "install.sh").write_bytes(source)
        run("python3", "tests/release_installer.py", work, cwd=ROOT)
        for name, data in files.items():
            sync(f"{REGISTRY}/{tag[1:]}/{name}", data, token)
        publish(work, tag, source)


if __name__ == "__main__":
    main()
