"""End-to-end setup RPC with disposable identities, private charon and nftables."""
import base64
import json
import hashlib
import os
import runpy
import shutil
import subprocess
from pathlib import Path
import charon_lab
from nft_check import CHAINS


def exercise(tmp):
    root = tmp / "usr"
    package = os.environ.get("TEST_PACKAGE_ROOT")
    shutil.copytree(Path(package or "root") / "usr", root)
    if package and ((root / "sbin/ike-pki").exists() or list(root.rglob("*.py"))):
        raise RuntimeError("Python leaked into package")
    if not package:
        shutil.copy("dist/ike-archive", root / "libexec/ike-manager/ike-archive")
    if not package:
        shutil.copy("dist/ike-crypto", root / "libexec/ike-manager/ike-crypto")
    home = tmp / "home"
    bindir = tmp / "bin"
    bindir.mkdir()
    rules = tmp / "rules"
    rules.mkdir()
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix == ".pyc" or path.name in ("ike-archive", "ike-crypto", "ppp-disconnect"):
            continue
        text = path.read_text()
        for source, target in [("/etc/ike-manager", home), ("/usr/share/nftables.d/chain-pre", rules),
                               ("/etc/init.d", bindir), ("/usr/libexec/ike-manager", root / "libexec/ike-manager")]:
            text = text.replace(source, str(target))
        path.write_text(text)
    for name in ("ike-compat", "ike-lns", "logger"):
        path = bindir / name
        path.write_text("#!/bin/sh\nexit 0\n")
        path.chmod(0o700)
    (bindir / "ike-compat").write_text("""#!/bin/sh
flag="$(dirname "$0")/enabled"
case "$1" in
    enabled) test -f "$flag";;
    enable) touch "$flag";;
    disable) rm -f "$flag";;
esac
""")
    # The system fw4 configuration is never read or reloaded.
    fw = bindir / "fw4"
    fw.write_text("""#!/usr/bin/python3
from pathlib import Path
import subprocess,sys
root = Path(__file__).resolve().parents[1] / 'rules'
script = 'delete table inet fw4\\ntable inet fw4 {\\n'
if sys.argv[1] == "reload" and (root / "fault").exists():
    (root / "fault").unlink()
    sys.exit(1)
for name, hook in %r.items():
    f = root / name / '60-ike-compat.nft'
    script += 'chain ' + name + ' { type ' + hook + '; policy accept;\\n'
    script += (f.read_text() if f.exists() else '') + '}\\n'
args = ['nft'] + (['-c'] if sys.argv[1] == 'check' else [])
subprocess.run(args + ['-f','-'], input=script + '}\\n', text=True, check=True)
""" % CHAINS)
    fw.chmod(0o700)
    os.environ["PATH"] = str(bindir) + ":" + os.environ["PATH"]
    subprocess.run(["nft", "add", "table", "inet", "fw4"], check=True)
    setup = root / "libexec/rpcd/ike.setup"
    ref = tmp / "reference.py"
    ref.write_text(Path("root/usr/sbin/ike-pki").read_text().replace("/etc/ike-manager", str(home)))
    pki = runpy.run_path(str(ref))

    def rpc(op, **args):
        endpoint = setup.with_name("ike.manager") if op in ("issue", "list", "renew", "revoke", "refresh", "server") else setup
        argv = [setup, "retire"] if op == "retire" else [endpoint, "call", op]
        response = subprocess.run(argv, input=json.dumps(args), text=True,
                                  capture_output=True, timeout=45, check=True)
        answer = json.loads(response.stdout)
        if "error" in answer:
            raise RuntimeError((op, answer["error"]))
        return answer

    def inventory():
        expected = pki["handle"](dict(op="list"))
        if os.environ.get("TEST_NATIVE_PKI") == "1" and rpc("list") != expected:
            raise RuntimeError("native inventory mismatch")
        return expected

    options = dict(host="vpn.example.test", address="192.0.2.1", dns="192.0.2.53",
                   pool="10.218.12.0/24", lpool="10.218.10.0/24", xpool="10.218.11.0/24",
                   v2=True, l2tp=False, xauth=False, lan="", out="", internet=False, home=False)
    rpc("save", **options)
    if not rpc("status")["initialized"]:
        raise RuntimeError("initialization failed")
    ca = inventory()["fingerprint"]
    rpc("save", **options)
    if package:
        before = inventory()
        saved_files = {path:path.read_bytes() for path in (home / "state.json", home / "compat.json",
                       Path("/etc/swanctl/x509/ike-manager.pem"))}
        (rules / "fault").touch()
        try:
            rpc("server", host="failed.example.test", serial=before["serverSerial"], months=12)
        except RuntimeError:
            if (rules / "fault").exists() or any(path.read_bytes() != raw for path, raw in saved_files.items()):
                raise RuntimeError("server rollback failed")
        else:
            raise RuntimeError("server reload failure ignored")
        rpc("server", host="renamed.example.test", serial=before["serverSerial"], months=12)
        if inventory()["host"] != "renamed.example.test" or inventory()["fingerprint"] != ca:
            raise RuntimeError("server replacement failed")
    for name in ("Keep", "Revoke"):
        if os.environ.get("TEST_NATIVE_PKI") == "1":
            rpc("issue", name=name, months=12, format="p12")
        else:
            pki["handle"](dict(op="issue", name=name, months=12, format="p12"))
    serial = next(c["serial"] for c in inventory()["clients"] if c["name"] == "Revoke")
    if os.environ.get("TEST_NATIVE_PKI") == "1":
        keep = next(c for c in inventory()["clients"] if c["name"] == "Keep")
        renewed = rpc("renew", name="Keep", serial=keep["serial"], months=12, format="p12")
        if not renewed.get("loaded") or "data" not in renewed:
            raise RuntimeError("renewal failed")
        result = rpc("revoke", name="Revoke", serial=serial)
        retry = rpc("refresh")
        if not retry.get("loaded") or retry["crlNumber"] != result["crlNumber"]:
            raise RuntimeError("unexpected CRL refresh")
        revoked = 2
    else:
        result = pki["handle"](dict(op="revoke", name="Revoke", serial=serial))
        revoked = 1
    if not result.get("loaded"):
        raise RuntimeError("CRL not published")
    original = (home / "state.json").read_bytes()
    old_cfg = json.loads((home / "compat.json").read_text())
    adapter = root / "libexec/ike-manager/archive.py"
    if not package:
        adapter.rename(tmp / "adapter")
    backup = rpc("backup")
    if (tmp / "adapter").exists():
        (tmp / "adapter").rename(adapter)
    data = bytearray()
    while len(data) < backup["size"]:
        data.extend(base64.b64decode(rpc("read", token=backup["token"], offset=len(data))["data"]))
    rpc("discard", token=backup["token"])
    rpc("retire")
    # Only the private test state is moved aside. Retire preserves it by design.
    home.rename(tmp / "original")
    def upload(blob):
        token = rpc("begin")["token"]
        for offset in range(0, len(blob), 12288):
            rpc("append", token=token, offset=offset,
                data=base64.b64encode(blob[offset:offset+12288]).decode())
        return token

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key, iv = os.urandom(32), os.urandom(12)
    legacy = iv + AESGCM(key).encrypt(iv, original, b"ike-pki-v1")
    old_token = upload(legacy)
    old = rpc("preview", token=old_token, key=base64.b64encode(key).decode())
    if old["revoked"] != revoked or old["fingerprint"] != ca or old["digest"] != hashlib.sha256(legacy).hexdigest():
        raise RuntimeError("legacy preview mismatch")
    rpc("discard", token=old_token)
    token = upload(data)
    preview = rpc("preview", token=token, key=backup["password"])
    if preview["revoked"] != revoked or preview["fingerprint"] != ca:
        raise RuntimeError("unexpected preview")
    if preview["digest"] != hashlib.sha256(data).hexdigest():
        raise RuntimeError("archive digest mismatch")
    flag = bindir / "enabled"
    flag.unlink()
    (rules / "fault").touch()
    try:
        rpc("restore", token=token, key=backup["password"], digest=preview["digest"])
    except RuntimeError:
        if (rules / "fault").exists() or flag.exists() or (home / "state.json").exists() or (home / "compat.json").exists():
            raise RuntimeError("failed restore left state or autostart enabled")
    else:
        raise RuntimeError("firewall failure was ignored")
    rpc("restore", token=token, key=backup["password"], digest=preview["digest"])
    if json.loads((home / "state.json").read_bytes()) != json.loads(original):
        raise RuntimeError("PKI changed")
    if json.loads((home / "compat.json").read_text()) != old_cfg:
        raise RuntimeError("configuration changed")
    if inventory()["fingerprint"] != ca:
        raise RuntimeError("CA changed")
    print("PASS: setup, repeat save, issue, revoke, retire, chunked backup/restore, CA and CRL")


if __name__ == "__main__":
    charon_lab.main(exercise)
