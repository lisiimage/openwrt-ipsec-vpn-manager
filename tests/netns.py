"""Optional Linux packet test. Run in a disposable OpenWrt guest as root."""
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
from nft_check import CHAINS, app


def call(*args, **kw):
    subprocess.run(args, check=True, timeout=5, **kw)


def endpoint(name, router, peer):
    # Create both ends inside the private router namespace first.
    call("ip", "link", "add", name, "type", "veth", "peer", "name", "endpoint")
    call("ip", "addr", "add", router + "/24", "dev", name)
    call("ip", "link", "set", name, "up")
    ns = os.open("/proc/self/ns/net", os.O_RDONLY)
    # A short-lived child gives ip link a PID for the isolated peer namespace.
    rd, wr = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(rd)
        os.unshare(os.CLONE_NEWNET)
        os.write(wr, b"1")
        os.close(wr)
        import signal
        signal.pause()
        os._exit(0)
    os.close(wr)
    try:
        if not os.read(rd, 1):
            raise RuntimeError("endpoint namespace failed")
        fd = os.open(f"/proc/{pid}/ns/net", os.O_RDONLY)
        call("ip", "link", "set", "endpoint", "netns", str(pid))
        os.setns(fd, os.CLONE_NEWNET)
        call("ip", "link", "set", "endpoint", "up")
        call("ip", "addr", "add", peer + "/24", "dev", "endpoint")
        call("ip", "route", "add", "default", "via", router)
    finally:
        os.setns(ns, os.CLONE_NEWNET)
        os.close(ns)
        os.close(rd)
        os.kill(pid, 15)
        os.waitpid(pid, 0)
    return fd


def main():
    original = os.stat("/proc/self/ns/net").st_ino
    os.unshare(os.CLONE_NEWNET)
    if os.stat("/proc/self/ns/net").st_ino == original:
        raise RuntimeError("network isolation failed")
    call("sysctl", "-q", "-w", "net.ipv4.ip_forward=1")
    router = os.open("/proc/self/ns/net", os.O_RDONLY)
    client = endpoint("ppp7", "10.218.10.1", "10.218.10.2")
    server = endpoint("lan0", "192.168.20.1", "192.168.20.2")
    os.setns(server, os.CLONE_NEWNET)
    call("ip", "addr", "add", "198.51.100.2/32", "dev", "endpoint")
    os.setns(router, os.CLONE_NEWNET)
    call("ip", "route", "add", "198.51.100.2/32", "dev", "lan0")
    call("nft", "add", "table", "inet", "lab")

    def probe(home, internet):
        os.setns(client, os.CLONE_NEWNET)
        try:
            for dest, expected in [("10.218.10.1", home), ("192.168.20.2", home),
                                   ("198.51.100.2", internet)]:
                rc = subprocess.run(["ping", "-c", "1", "-W", "1", dest],
                                    stdout=subprocess.DEVNULL, timeout=4).returncode
                if rc != (0 if expected else 1):
                    raise AssertionError((dest, expected, rc))
        finally:
            os.setns(router, os.CLONE_NEWNET)

    def rules(home, internet):
        cfg = dict(app["EMPTY"], l2tp=True, address="192.168.20.1", dns="192.168.20.1",
                   out="lan0", access=dict(lan="lan0", home=home, internet=internet))
        return app["firewall"](cfg)

    def backend(cmd, op):
        nonlocal fault
        if cmd != "fw4" or op not in ("check", "reload"):
            raise RuntimeError("unexpected command")
        script = "delete table inet lab\ntable inet lab {\n"
        for chain, hook in CHAINS.items():
            path = root / chain / "60-ike-compat.nft"
            body = path.read_text() if path.exists() else ""
            script += "chain %s { type %s; policy accept;\n%s}\n" % (chain, hook, body)
        args = ["nft"] + (["-c"] if op == "check" else [])
        call(*args, "-f", "-", input=script + "}\n", text=True)
        if op == "reload" and fault:
            fault = False
            raise app["Problem"]("post-commit error")

    fault = False
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with patch.dict(app["apply_rules"].__globals__, RULES=root, run=backend):
            for policy in [(True, True), (True, False), (False, True), (False, False)]:
                app["apply_rules"](rules(*policy))
                probe(*policy)
            fault = True
            try:
                app["apply_rules"](rules(True, True))
            except app["Problem"] as exc:
                if str(exc) != "post-commit error":
                    raise
            else:
                raise AssertionError("fault injection missed")
            probe(False, False)
    print("PASS: 12 access checks + 3 post-rollback checks")


if __name__ == "__main__":
    main()
