"""Offline tests. All secrets generated per run, no router access."""

import copy
import json
import runpy
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

app = runpy.run_path("root/usr/libexec/rpcd/ike.setup")
C = app["C"]
P = app["pki"]()


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            P["handle"](dict(op="init", host="vpn.example.test"), home)
            P["handle"](dict(op="issue", name="test", months=12, format="p12"), home)
            row = P["handle"](dict(op="list"), home)["clients"][0]
            P["handle"](dict(op="revoke", name="test", serial=row["serial"]), home)
            cls.db = json.loads((home / "state.json").read_bytes())

    def setUp(self):
        self.c = dict(
            C["EMPTY"],
            v2=True,
            host=self.db["host"],
            address="198.51.100.1",
            dns="192.0.2.1",
            xauth=True,
            l2tp=True,
            psk=secrets.token_hex(24),
            users={
                "test": dict(password=secrets.token_hex(20), l2tp=True, xauth=False),
                "other": dict(password=secrets.token_hex(20), l2tp=False, xauth=True),
                "off": dict(password=secrets.token_hex(20), l2tp=False, xauth=False),
            },
        )

    def test_roundtrip(self):
        blob, key = app["encrypt"](self.db, self.c)
        for value in [
            self.c["psk"],
            self.c["users"]["test"]["password"],
            self.db["ca"]["key"],
        ]:
            self.assertNotIn(value.encode(), blob)
        self.assertEqual(app["decrypt"](blob, key), (self.db, self.c))
        self.assertNotIn("psk", app["public"](self.c))
        self.assertNotIn("users", app["public"](self.c))
        with self.assertRaises(C["Problem"]):
            app["decrypt"](blob[:-1] + bytes([blob[-1] ^ 1]), key)
        with self.assertRaises(C["Problem"]):
            app["decrypt"](blob, "wrong")

    def test_no_pki(self):
        self.c["v2"] = False
        self.assertEqual(app["decrypt"](*app["encrypt"](None, self.c)), (None, self.c))

    def test_stale_preview(self):
        blob, key = app["encrypt"](self.db, self.c)
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            with patch.dict(
                app["restore_data"].__globals__,
                STATE=state,
                CONFIG=Path(tmp) / "config",
                check_config=lambda c, db: None,
                activate=lambda db, c: self.fail("unexpected write"),
            ):
                with self.assertRaises(C["Problem"]):
                    app["restore_data"](blob, key, "bad")
                self.assertFalse(state.exists())
                state.touch()
                with self.assertRaises(C["Problem"]):
                    app["restore_data"](blob, key)

    def test_mixed_profiles(self):
        conf = C["swan"](self.c)
        for name in (
            "im-v2",
            "im-l2tp",
            "im-xauth",
            "im-v2pool",
            "im-xpool",
            "revocation = strict",
        ):
            self.assertIn(name, conf)
        self.assertNotIn(self.c["users"]["off"]["password"].encode().hex(), conf)
        c = copy.deepcopy(self.c)
        c.update(xauth=False, l2tp=False)
        self.assertNotIn("secrets", C["swan"](c))
        self.assertIn("27103", C["firewall"](c)["input"])


if __name__ == "__main__":
    unittest.main()
