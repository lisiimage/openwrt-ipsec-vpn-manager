"""Offline v3 reference. Run from the repo root with Python and cryptography."""
import json
import runpy
import tempfile
import time
from pathlib import Path

setup = runpy.run_path("root/usr/libexec/ike-manager/archive.py")
pki = setup["pki"]()
metrics = {}


def timed(label, operation, *args):
    start = time.monotonic()
    result = operation(*args)
    metrics[label + "_ms"] = round(1000 * (time.monotonic() - start), 2)
    return result


def check():
    with tempfile.TemporaryDirectory() as directory:
        home = Path(directory)
        host = "vpn.example.test"
        timed("init", pki["handle"], dict(op="init", host=host), home)
        for name in ("Keep", "Revoke"):
            timed("issue_" + name, pki["handle"],
                  dict(op="issue", name=name, months=12, format="p12"), home)
        rows = pki["handle"](dict(op="list"), home)["clients"]
        serial = next(row["serial"] for row in rows if row["name"] == "Revoke")
        pki["handle"](dict(op="revoke", name="Revoke", serial=serial), home)
        db = json.loads((home / "state.json").read_bytes())
        cfg = dict(setup["C"]["EMPTY"], host=host, v2=True)
        blob, key = timed("encrypt", setup["encrypt"], db, cfg)
        if timed("decrypt", setup["decrypt"], blob, key) != (db, cfg):
            raise RuntimeError("archive changed PKI or configuration")
        for data, secret in [(blob[:-1], key), (blob, "A" * 43 + "=")]:
            try:
                setup["decrypt"](data, secret)
            except setup["C"]["Problem"]:
                continue
            raise RuntimeError("invalid archive accepted")
        metrics["archive_bytes"] = len(blob)
        status = Path("/proc/self/status")
        if status.exists():
            for line in status.read_text().splitlines():
                if line.startswith("VmHWM:"):
                    metrics["python_peak_kib"] = int(line.split()[1])
        print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    check()
