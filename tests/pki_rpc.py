"""Run the deployed ucode manager with isolated state and no Python adapter."""
import base64
import json
import os
from pathlib import Path
import plistlib
import runpy
import shutil
import subprocess
import tempfile
import unittest

from cryptography.hazmat.primitives.serialization import pkcs12

pki = runpy.run_path("root/usr/sbin/ike-pki")


class NativeRPC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = d = Path(tmp.name)
        cls.home = d / "home"
        cls.rpc = d / "rpcd/ike.manager"
        cls.rpc.parent.mkdir()
        shutil.copy("root/usr/libexec/rpcd/ike.manager", cls.rpc)
        lib = d / "ike-manager"
        lib.mkdir()
        for name in ("runtime.uc", "pki.uc"):
            source = Path("root/usr/libexec/ike-manager") / name
            (lib / name).write_text(source.read_text().replace("/etc/ike-manager", str(cls.home)))
        shutil.copy("dist/ike-crypto", lib)
        (d / "logger").write_text('#!/bin/sh\necho "$*" >> "$LAB/log"\n')
        (d / "logger").chmod(0o700)
        cls.env = dict(os.environ, LAB=str(d), PATH=str(d))
        if cls.call("list") != dict(initialized=False, clients=[]):
            raise RuntimeError("unexpected initial state")
        pki["handle"](dict(op="init", host="vpn.example.test"), cls.home)
        for name in ("Tablet_1", "Old"):
            pki["handle"](dict(op="issue", name=name, format="p12", months=6), cls.home)
        old = pki["handle"](dict(op="list"), cls.home)["clients"][1]
        pki["handle"](dict(op="revoke", name="Old", serial=old["serial"]), cls.home)
        cls.expected = pki["handle"](dict(op="list"), cls.home)
        cls.state = cls.home / "state.json"
        cls.initial = cls.state.read_bytes()

    @classmethod
    def call(cls, op, **args):
        r = subprocess.run([cls.rpc, "call", op], input=json.dumps(args), env=cls.env,
                           capture_output=True, text=True, check=True, timeout=20)
        return json.loads(r.stdout)

    def test_inventory(self):
        self.assertEqual(self.call("list"), self.expected)
        self.assertEqual(self.initial, self.state.read_bytes())

    def test_profiles(self):
        db = json.loads(self.initial)
        ca = pki["pair"](db["ca"])[1]
        der = ca.public_bytes(pki["ser"].Encoding.DER)
        leaf = pki["pair"](db["clients"]["Tablet_1"])[1]
        for fmt in ("p12", "sswan", "mobileconfig"):
            with self.subTest(fmt=fmt):
                r = self.call("export", name="Tablet_1", format=fmt, serial=format(leaf.serial_number, "X"))
                self.assertNotIn("error", r)
                raw = base64.b64decode(r["data"])
                if fmt == "sswan":
                    profile = json.loads(raw)
                    self.assertEqual(profile["local"]["id"], "Tablet_1")
                    self.assertEqual(base64.b64decode(profile["remote"]["cert"]), der)
                    raw = base64.b64decode(profile["local"]["p12"])
                if fmt == "mobileconfig":
                    root, client, vpn = plistlib.loads(raw)["PayloadContent"]
                    self.assertEqual(root["PayloadContent"], der)
                    self.assertNotIn("Password", client)
                    self.assertEqual(vpn["IKEv2"]["PayloadCertificateUUID"], client["PayloadUUID"])
                    self.assertEqual(vpn["IKEv2"]["RemoteIdentifier"], db["host"])
                    raw = client["PayloadContent"]
                key, cert, chain = pkcs12.load_key_and_certificates(raw, r["password"].encode())
                self.assertEqual(cert, leaf)
                self.assertEqual(chain, [ca])
                self.assertEqual(key.public_key(), leaf.public_key())
                self.assertNotIn(r["password"], (self.base / "log").read_text())
        self.assertEqual(self.initial, self.state.read_bytes())

    def test_mutations(self):
        self.addCleanup(self.state.write_bytes, self.initial)
        live, old = self.expected["clients"]
        for row in (live, dict(old, serial="BAD")):
            self.assertIn("error", self.call("delete", name=row["name"], serial=row["serial"]))
        for months in (0, 121, "1", True):
            self.assertIn("error", self.call("issue", name="New", months=months, format="p12"))
        self.assertIn("error", self.call("issue", name="Tablet_1", months=6, format="p12"))
        self.assertEqual(self.state.read_bytes(), self.initial)
        self.assertEqual(self.call("delete", name="Old", serial=old["serial"]), {"ok": True})
        r = self.call("issue", name="Old", months=6, format="mobileconfig")
        self.assertNotIn("error", r)
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        now = pki["handle"](dict(op="list"), self.home)
        self.assertEqual(self.call("list"), now)
        self.assertFalse(now["clients"][1]["revoked"])
        self.assertNotEqual(now["clients"][1]["serial"], old["serial"])
        db = json.loads(self.state.read_bytes())
        self.assertEqual(db["crl"], json.loads(self.initial)["crl"])
        self.assertTrue(db["events"][-1].endswith(" issue Old"))
        self.assertTrue(db["events"][-2].endswith(" delete Old"))
        pki["validate"](db, pki["dt"].datetime.now(pki["dt"].timezone.utc))

    def test_rejections(self):
        live, old = self.expected["clients"]
        for row, fmt in ((old, "p12"), (dict(live, serial="BAD"), "sswan"), (live, "invalid")):
            r = self.call("export", name=row["name"], serial=row["serial"], format=fmt)
            self.assertEqual(set(r), {"error"})
        db = json.loads(self.initial)
        try:
            db["server"]["key"] = db["ca"]["key"]
            self.state.write_text(json.dumps(db))
            self.assertEqual(set(self.call("list")), {"error"})
            db = json.loads(self.initial)
            db["crl"] = "invalid"
            self.state.write_text(json.dumps(db))
            self.assertEqual(set(self.call("list")), {"error"})
        finally:
            self.state.write_bytes(self.initial)


if __name__ == "__main__":
    unittest.main()
