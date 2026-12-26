"""Run the actual PPP hooks against a disposable procfs/sysfs fixture."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from sessions import X

SRC = Path("root/usr/libexec/ike-manager")
TRANSPORT = X.replace("im-xauth", "im-l2tp").replace("27102", "27101")


class PPP(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lab = lab = Path(tmp.name)
        self.run_dir = lab / "run"
        self.run_dir.mkdir()
        self.proc = lab / "proc/321"
        self.proc.mkdir(parents=True)
        self.net = lab / "net/ppp7"
        (self.net / "statistics").mkdir(parents=True)
        for name in ("sessions", "swanctl.uc", "sa.uc", "parse-sa.uc", "ppp-up.uc"):
            shutil.copy(SRC / name, lab / name)
        module = (SRC / "ppp.uc").read_text()
        for original, target in [("/proc", "proc"), ("/sys/class/net", "net"),
                                 ("/var/run/ike-compat", "run")]:
            module = module.replace("'" + original + "'", repr(str(lab / target)))
        (lab / "ppp.uc").write_text(module)
        (self.run_dir / "pid").write_text("99\n")
        (self.proc / "exe").symlink_to("/usr/sbin/pppd")
        (self.proc / "cmdline").write_bytes(
            b"pppd\0pppol2tp_lns_mode\0" + bytes(self.run_dir / "options") + b"\0")
        (self.proc / "stat").write_text("321 (pppd) S 99 " + "0 " * 17 + "9988 0\n")
        (self.net / "flags").write_text("0x1001\n")
        (self.net / "statistics/rx_bytes").write_text("345\n")
        (self.net / "statistics/tx_bytes").write_text("678\n")
        self.state = self.run_dir / "ppp7.json"

    def up(self, hook="ppp-up.uc", iface="ppp7", address="10.218.10.2"):
        return subprocess.run([self.lab / hook, iface, "tty", "0", "10.218.10.1",
                               address, "192.0.2.2"], capture_output=True, timeout=4,
                              env=dict(os.environ, PPPD_PID="321", PEERNAME="Alice"))

    def rows(self, raw=TRANSPORT):
        return json.loads(subprocess.check_output(
            ["ucode", self.lab / "parse-sa.uc", "compat", "live"],
            input=raw.encode(), timeout=4))["rows"]

    def test_hooks(self):
        for hook in ("ppp-up.uc", "sessions"):
            self.state.unlink(missing_ok=True)
            result = self.up(hook)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
            row, = self.rows()
            self.assertEqual((row["token"], row["name"], row["rx"], row["tx"]),
                             ("p-321-9988", "Alice", 345, 678))
            self.assertFalse(self.rows(TRANSPORT.replace("192.0.2.2", "192.0.2.3")))
            self.assertFalse(list(self.run_dir.glob(".up.*")))

    def test_stale_and_down(self):
        self.assertEqual(self.up().returncode, 0)
        for file, value in [(self.net / "flags", "0x1000"), (self.run_dir / "pid", "98"),
                            (self.proc / "cmdline", "pppd"), (self.state, "{"),
                            (self.net / "statistics/rx_bytes", "bad"),
                            (self.proc / "stat", (self.proc / "stat").read_text().replace("9988", "9989"))]:
            with self.subTest(file=file):
                before = file.read_bytes()
                file.write_text(value)
                self.assertFalse(self.rows())
                file.write_bytes(before)
        (self.proc / "exe").unlink()
        self.assertFalse(self.rows())

    def test_bad_callback(self):
        self.assertNotEqual(self.up(iface="../ppp7").returncode, 0)
        self.assertNotEqual(self.up(address="300.0.0.1").returncode, 0)
        (self.run_dir / "pid").write_text("23")
        self.assertNotEqual(self.up().returncode, 0)
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
