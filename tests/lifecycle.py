"""LNS deployment sequencing using only private paths and fake service controls."""
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

app = runpy.run_path("root/usr/libexec/ike-manager/compat.py")


class Lifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.conf = self.root / "swan.conf"
        self.cfg = dict(app["EMPTY"], address="192.0.2.1", dns="192.0.2.53",
                        l2tp=True, psk="K" * 32,
                        users={"Lab": dict(password="X" * 16, l2tp=True, xauth=False)})
        self.events = []
        self.reject = None

        def lns(op, address=""):
            self.events.append(op)
            if op == self.reject:
                raise app["Problem"]("rejected")
            if op != "stop":
                self.assertEqual(address, self.cfg["address"])
                self.assertTrue((self.root / "lns.conf").exists())

        ctx = patch.dict(app["deploy"].__globals__, RUN=self.root, CONF=self.conf,
                         lns=lns, apply_rules=lambda rules: self.events.append("fw4"),
                         reload_services=lambda c, old: self.events.append("swan"))
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_switch(self):
        app["deploy"](self.cfg, app["EMPTY"])
        self.assertEqual(self.events, ["stop", "fw4", "guard", "swan", "start"])
        self.assertEqual((self.root / "chap").stat().st_mode & 0o777, 0o600)
        self.events.clear()
        app["deploy"](self.cfg, self.cfg)
        self.assertEqual(self.events, ["fw4", "guard", "swan", "start"])
        self.events.clear()
        app["deploy"](app["EMPTY"], self.cfg)
        self.assertEqual(self.events, ["stop", "fw4", "swan"])
        for name in ("lns.conf", "options", "chap", "swan.conf"):
            self.assertFalse((self.root / name).exists())

    def test_guard_failure(self):
        self.reject = "guard"
        with self.assertRaises(app["Problem"]):
            app["deploy"](self.cfg, app["EMPTY"])
        self.assertEqual(self.events, ["stop", "fw4", "guard"])
        self.assertFalse(self.conf.exists())

    def test_stop_failure(self):
        self.reject = "stop"
        with self.assertRaises(app["Problem"]):
            app["deploy"](self.cfg, app["EMPTY"])
        self.assertEqual(self.events, ["stop"])
        self.assertFalse(list(self.root.iterdir()))


if __name__ == "__main__":
    unittest.main()
