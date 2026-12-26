"""Exercise the deployed ucode entry point with disposable state and a closed PATH."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

BASE = Path("root/usr/libexec")
SECRET = "demo-password-123"
USER = dict(name="Alice", password=SECRET, xauth=True, l2tp=False)


class RPC(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lab = d = Path(tmp.name)
        self.lib = d / "ike-manager"
        shutil.copytree(BASE / "ike-manager", self.lib)
        self.rpc = d / "rpcd/ike.compat"
        self.rpc.parent.mkdir()
        shutil.copy(BASE / "rpcd/ike.compat", self.rpc)
        self.home = d / "home"
        self.state = self.home / "compat.json"
        self.home.mkdir()
        # Stock OpenWrt may ship nftables.d without chain-pre.
        (d / "conf").mkdir()
        (d / "bin").mkdir()
        self.env = dict(os.environ, PATH=str(d / "bin"), LAB=str(d))
        for name in ("ucode", "cat"):
            (d / "bin" / name).symlink_to(shutil.which(name))
        for name in ("compat.uc", "lns.uc", "runtime.uc"):
            path = self.lib / name
            text = path.read_text()
            for old, new in [("/etc/ike-manager", "home"), ("/var/run/ike-compat", "run"),
                             ("/etc/swanctl/conf.d", "conf"), ("/etc/init.d", "bin"),
                             ("/usr/share/nftables.d/chain-pre", "rules"),
                             ("/etc/xl2tpd", "xl2tpd"), ("/bin/sync", "bin/sync")]:
                text = text.replace(old, str(d / new))
            path.write_text(text)
        for name in ("logger", "sync", "logread", "swanctl", "fw4", "ip", "ike-compat",
                     "ike-lns", "xl2tpd", "netstat"):
            path = d / "bin" / name
            path.write_text("""#!/bin/sh
cd "$LAB" || exit 2
name=${0##*/}
echo "$name $*" >> trace
case "$name $1" in
  "ip -4") [ "$2" != addr ] || echo "inet 192.0.2.1/24";;
  "swanctl --list-conns") [ ! -s conf/ike-compat.conf ] || echo "im-xauth: IKEv1";;
  "fw4 reload") if [ -f fault ]; then /bin/rm fault; exit 1; fi;;
  "ike-compat enabled"|"xl2tpd enabled") exit 1;;
  "logread " ) echo 'unrelated: hidden'; echo 'ike-compat: op=user result=ok';;
esac
exit 0
""")
            path.chmod(0o700)
        self.cfg = dict(l2tp=False, xauth=True, psk="Z" * 24, address="192.0.2.1",
                        dns="192.0.2.53", lpool="10.218.10.0/24", xpool="10.218.11.0/24", out="")

    def call(self, op, **q):
        args = [self.rpc, op] if op in ("boot", "list", "rebind") else [self.rpc, "call", op]
        p = subprocess.run(args, env=self.env, input=json.dumps(q), capture_output=True,
                           text=True, timeout=10, check=True)
        return json.loads(p.stdout)

    def test_redaction(self):
        self.assertEqual(self.call("user", **USER), {"ok": True})
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.call("user", **dict(USER, password="")), {"ok": True})
        self.assertEqual(json.loads(self.state.read_text())["users"]["Alice"]["password"], SECRET)
        status = self.call("status")
        self.assertNotIn(SECRET, json.dumps(status))
        self.assertNotIn(SECRET, (self.lab / "trace").read_text())
        self.assertNotIn("hidden", status["log"])
        self.assertIn("op=user", status["log"])
        self.assertEqual(status["sessions"], 0)
        self.assertEqual(status["users"], [dict(name="Alice", l2tp=False, xauth=True)])
        self.assertEqual(self.call("remove", name="Alice"), {"ok": True})
        self.assertIn("error", self.call("remove", name="Alice"))

    def test_contract(self):
        self.assertEqual(set(self.call("list")), {"disconnect","status","releasePort","configure","user","remove"})
        self.assertEqual(self.call("boot"), {"ok": True})
        self.assertEqual(self.call("rebind"), {"ok": True})
        self.assertIn("error", self.call("arbitrary"))
        self.assertIn("error", self.call("disconnect", token="bad"))
        self.assertIn("error", self.call("user", **dict(USER, password="bad")))
        self.assertFalse(self.state.exists())

    def test_failure_and_recovery(self):
        self.assertEqual(self.call("user", **USER), {"ok": True})
        before = self.state.read_bytes()
        (self.lab / "fault").touch()
        failure = self.call("configure", **self.cfg)
        self.assertIn("fw4", failure["error"])
        self.assertEqual(self.state.read_bytes(), before)
        self.assertFalse(list((self.lab / "rules").glob("*/*.nft")))
        self.assertIn("ike-compat disable", (self.lab / "trace").read_text())
        self.assertEqual(self.call("configure", **self.cfg), {"ok": True})
        self.assertEqual(self.call("boot"), {"ok": True})
        self.assertTrue(self.call("status")["xauthUp"])
        self.assertIn("error", self.call("remove", name="Alice"))
        self.assertNotIn(self.cfg["psk"], (self.lab / "trace").read_text())

    def test_lock(self):
        with (self.home / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with subprocess.Popen([self.rpc, "call", "user"], env=self.env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True) as p:
                p.stdin.write(json.dumps(USER) + "\n")
                p.stdin.flush()
                time.sleep(0.15)
                fcntl.flock(lock, fcntl.LOCK_UN)
                self.assertIsNone(p.poll())
                self.assertFalse(self.state.exists())
                self.assertEqual(json.loads(p.communicate(timeout=5)[0]), {"ok": True})


if __name__ == "__main__":
    unittest.main()
