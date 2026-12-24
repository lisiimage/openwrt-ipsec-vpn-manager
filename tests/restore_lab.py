"""End-to-end setup RPC with disposable identities, private charon and nftables."""
import base64
import json
import os
import runpy
import shutil
import subprocess
from pathlib import Path
import charon_lab
from nft_check import CHAINS


def exercise(tmp):
    root = tmp / "usr"
    shutil.copytree("root/usr", root)
    if os.environ.get("TEST_NATIVE_ARCHIVE") == "1":
        shutil.copy("dist/ike-archive", root / "libexec/ike-manager/ike-archive")
    if os.environ.get("TEST_NATIVE_PKI") == "1":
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
    # The system fw4 configuration is never read or reloaded.
    fw = bindir / "fw4"
    fw.write_text("""#!/usr/bin/python3
from pathlib import Path
import subprocess,sys
root = Path(__file__).resolve().parents[1] / 'rules'
script = 'delete table inet fw4\\ntable inet fw4 {\\n'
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
    pki = runpy.run_path(str(root / "sbin/ike-pki"))

    def rpc(op, **args):
        argv = [setup, "retire"] if op == "retire" else [setup, "call", op]
        response = subprocess.run(argv, input=json.dumps(args), text=True,
                                  capture_output=True, timeout=45, check=True)
        answer = json.loads(response.stdout)
        if "error" in answer:
            raise RuntimeError((op, answer["error"]))
        return answer

    def inventory():
        return pki["handle"](dict(op="list"))

    options = dict(host="vpn.example.test", address="192.0.2.1", dns="192.0.2.53",
                   pool="10.218.12.0/24", lpool="10.218.10.0/24", xpool="10.218.11.0/24",
                   v2=True, l2tp=False, xauth=False, lan="", out="", internet=False, home=False)
    rpc("save", **options)
    if not rpc("status")["initialized"]:
        raise RuntimeError("initialization failed")
    ca = inventory()["fingerprint"]
    rpc("save", **options)
    for name in ("Keep", "Revoke"):
        pki["handle"](dict(op="issue", name=name, months=12, format="p12"))
    serial = next(c["serial"] for c in inventory()["clients"] if c["name"] == "Revoke")
    result = pki["handle"](dict(op="revoke", name="Revoke", serial=serial))
    if not result.get("loaded"):
        raise RuntimeError("CRL not published")
    original = (home / "state.json").read_bytes()
    old_cfg = json.loads((home / "compat.json").read_text())
    adapter = root / "libexec/ike-manager/archive.py"
    if os.environ.get("TEST_NATIVE_ARCHIVE") == "1":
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
    token = rpc("begin")["token"]
    for offset in range(0, len(data), 12288):
        rpc("append", token=token, offset=offset, data=base64.b64encode(data[offset:offset+12288]).decode())
    preview = rpc("preview", token=token, key=backup["password"])
    if preview["revoked"] != 1 or preview["fingerprint"] != ca:
        raise RuntimeError("unexpected preview")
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
