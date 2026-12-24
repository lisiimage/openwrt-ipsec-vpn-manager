"""Offline renderer, validation and secret handling tests. No network calls."""

import json
import runpy
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

m = runpy.run_path("root/usr/libexec/ike-manager/compat.py")


class LogTests(unittest.TestCase):
    def test_logread(self):
        with patch.object(m["subprocess"], "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = (
                b"user.info ike-setup: op=save result=ok\n"
                b"unrelated: hidden\n"
                b"user.info ike-compat[42]: op=configure result=failed\n"
            )
            result = m["live"]()
            self.assertFalse(result["logError"])
            self.assertIn("ike-setup:", result["log"])
            self.assertIn("ike-compat[42]", result["log"])
            self.assertNotIn("hidden", result["log"])
            run.return_value.stdout = b""
            self.assertFalse(m["live"]()["logError"])
            run.return_value.returncode = 1
            self.assertTrue(m["live"]()["logError"])


class Compat(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(
            m["EMPTY"],
            address="198.51.100.8",
            dns="192.0.2.53",
            psk=secrets.token_hex(16),
            users={
                "one": dict(password=secrets.token_hex(12), l2tp=True, xauth=False),
                "two": dict(password=secrets.token_hex(12), l2tp=False, xauth=True),
            },
        )
        self.ctx = patch.dict(
            m["main"].__globals__,
            run=lambda *args: "inet 198.51.100.8/24" if "addr" in args else "",
        )
        self.ctx.start()
        self.addCleanup(self.ctx.stop)

    def test_permissions(self):
        for l, x in ((False, False), (True, False), (False, True), (True, True)):
            c = dict(self.cfg, l2tp=l, xauth=x)
            m["validate"](c)
            conf = m["swan"](c)
            self.assertEqual("im-l2tp" in conf, l)
            self.assertEqual("im-xauth" in conf, x)
            self.assertNotIn(c["users"]["one"]["password"].encode().hex(), conf)
            self.assertEqual(c["users"]["two"]["password"].encode().hex() in conf, x)
            files = m["ppp"](c)
            self.assertEqual(bool(files), l)
            if l:
                self.assertIn("one", files["chap"])
                self.assertNotIn("two", files["chap"])
                self.assertIn("require-mschap-v2", files["options"])
                rules = m["firewall"](c)["input"]
                self.assertLess(
                    rules.index("ipsec in reqid 27101"),
                    rules.index("1701 counter drop"),
                )

    def test_revoke_scope(self):
        old = dict(self.cfg, l2tp=True, xauth=True)
        new = json.loads(json.dumps(old))
        new["users"]["one"]["l2tp"] = False
        self.assertTrue(m["must_disconnect"](new, old, "l2tp"))
        self.assertFalse(m["must_disconnect"](new, old, "xauth"))
        self.assertIn("ipsec out reqid 27101", m["firewall"](old)["output"])

    def test_invalid(self):
        for invalid in [
            dict(psk="weak"),
            dict(users={}),
            dict(address="bad"),
            dict(out="../"),
            dict(xpool=self.cfg["lpool"]),
            dict(lpool="10.0.0.0/8"),
            dict(users={"bad\nname": self.cfg["users"]["one"]}),
        ]:
            with self.assertRaises(m["Problem"]):
                m["validate"](dict(self.cfg, l2tp=True, **invalid))

    def test_pool(self):
        def fake(*args):
            if "--list-pools" in args:
                return "get-pools reply {home {base=10.218.10.10 size=240 online=0 offline=0}}"
            return "inet 198.51.100.8/24"

        with (
            patch.dict(m["main"].__globals__, run=fake),
            self.assertRaisesRegex(m["Problem"], "IPsec"),
        ):
            m["validate"](dict(self.cfg, l2tp=True))

    def test_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "state"
            with patch.dict(
                m["main"].__globals__,
                HOME=root,
                RUN=root,
                STATE=path,
                live=lambda: {},
                stock_idle=lambda: False,
            ):
                m["put"](path, json.dumps(self.cfg))
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                public = json.dumps(m["main"]("status", {}))
                self.assertNotIn(self.cfg["psk"], public)
                for u in self.cfg["users"].values():
                    self.assertNotIn(u["password"], public)
                m["main"]("user", dict(name="one", password="", l2tp=False, xauth=True))
                self.assertEqual(
                    json.loads(path.read_bytes())["users"]["one"]["password"],
                    self.cfg["users"]["one"]["password"],
                )


if __name__ == "__main__":
    unittest.main()
