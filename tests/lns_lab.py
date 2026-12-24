"""OpenWrt integration test with private network, /var/run and disposable xl2tpd."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import socket
from charon_lab import isolate

SOURCE = Path("root/usr/libexec/ike-manager/lns.uc")
ADDRESS = "192.0.2.1"


def main():
    os.umask(0o077)
    isolate()
    app = runpy.run_path("root/usr/libexec/ike-manager/compat.py")
    cfg = dict(app["EMPTY"], address=ADDRESS, l2tp=True, dns="192.0.2.53",
               users={"Lab": dict(l2tp=True, xauth=False, password="X" * 16)}, psk="Y" * 32)
    d = app["RUN"]
    d.mkdir()
    for key, data in app["ppp"](cfg).items():
        app["put"](d / key, data)
    rules = app["firewall"](cfg)

    def table(output):
        script = "table inet fw4 {\nchain input { type filter hook input priority filter;\n"
        script += rules["input"] + "}\nchain output { type filter hook output priority filter;\n"
        script += output + "}\n}\n"
        subprocess.run(["nft", "-f", "-"], input=script, text=True, check=True)

    with tempfile.TemporaryDirectory() as tmp:
        # Never call the host procd. The test owns the foreground daemon below.
        service = Path(tmp) / "service"
        service.write_text('#!/bin/sh\n[ "$1" = running ]\n')
        service.chmod(0o700)
        script = Path(tmp) / "lns.uc"
        script.write_text(SOURCE.read_text().replace("'/etc/init.d/ike-lns'", repr(str(service))))

        def invoke(op, ok, address=ADDRESS):
            proc = subprocess.run(["ucode", script, op, address], capture_output=True, timeout=15)
            if bool(proc.returncode) == ok or json.loads(proc.stdout).get("ok", False) != ok:
                raise AssertionError((op, proc.returncode, proc.stdout, proc.stderr))

        invoke("guard", False)
        table("")
        invoke("guard", False)
        subprocess.run(["nft", "delete", "table", "inet", "fw4"], check=True)
        table(rules["output"].splitlines()[0] + "\n")
        invoke("guard", False)
        subprocess.run(["nft", "delete", "table", "inet", "fw4"], check=True)
        table(rules["output"])
        invoke("guard", True)
        invoke("guard", False, "192.0.2.2")
        daemon = subprocess.Popen(["/usr/sbin/xl2tpd", "-D", "-c", d / "lns.conf",
                                   "-p", d / "pid", "-C", d / "control"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            invoke("start", True)
            if int((d / "pid").read_text()) != daemon.pid:
                raise RuntimeError("unexpected process")
        finally:
            daemon.terminate()
            try:
                daemon.wait(timeout=4)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as unrelated:
            unrelated.bind((ADDRESS, 1701))
            (d / "pid").write_text(str(os.getpid()))
            invoke("start", False)
            invoke("stop", False)
            service.write_text('#!/bin/sh\n[ "$1" = stop ]\n')
            invoke("stop", True)
        print("PASS: isolated L2TP guard and listener checks")


if __name__ == "__main__":
    main()
