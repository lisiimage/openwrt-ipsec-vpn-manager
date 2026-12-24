import base64
import json
import plistlib
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.serialization import pkcs12

m = runpy.run_path("root/usr/sbin/ike-pki")


class Lab(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.home = self.d / "lab"
        self.host = "vpn.example.test"
        self.call("init", host=self.host)

    def call(self, op, **kw):
        return m["handle"](dict(op=op, **kw), self.home)

    def issue(self, name):
        return self.call("issue", name=name, format="mobileconfig", months=12)

    def state(self):
        return json.loads((self.home / "state.json").read_bytes())

    def test_public_identity(self):
        ip = "11.22.33.44"
        for bad in ("10.0.0.2", "999.1.1.1", "224.0.0.1", "0.0.0.0", "127.0.0.1", "100.64.0.1"):
            with self.assertRaises(ValueError):
                m["checkhost"](bad)
        old = self.call("list")
        self.call("server", host=ip, months=12, serial=old["serverSerial"])
        self.assertEqual(old["fingerprint"], self.call("list")["fingerprint"])
        cert = m["pair"](self.state()["server"])[1]
        x509 = m["x509"]
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        self.assertIsInstance(san[0], x509.IPAddress)
        self.assertEqual(str(san[0].value), ip)
        data = self.issue("Tablet")
        ike = plistlib.loads(base64.b64decode(data["data"]))["PayloadContent"][2]["IKEv2"]
        self.assertEqual((ike["RemoteAddress"], ike["RemoteIdentifier"]), (ip, ip))
        data = self.call("issue", name="Phone", format="sswan", months=12)
        remote = json.loads(base64.b64decode(data["data"]))["remote"]
        self.assertEqual((remote["addr"], remote["id"]), (ip, ip))
        self.assertIn("id = " + ip + "\n", runpy.run_path("root/usr/libexec/ike-manager/compat.py")["swan"](
            dict(v2=True, l2tp=False, xauth=False, address="10.0.0.1",
                 host=ip, pool="10.1.0.0/24", dns="10.0.0.1", users={}, psk="")))

    def test_renewal(self):
        self.issue("Phone")
        old = self.call("list")
        before = self.state()
        self.call(
            "server", host="changed.example.test", months=12, serial=old["serverSerial"]
        )
        self.call(
            "renew",
            name="Phone",
            serial=old["clients"][0]["serial"],
            months=18,
            format="sswan",
        )
        new = self.call("list")
        self.assertEqual(new["host"], "changed.example.test")
        self.assertEqual(old["fingerprint"], new["fingerprint"])
        self.assertNotEqual(old["clients"][0]["serial"], new["clients"][0]["serial"])
        db = self.state()
        (self.d / "x509crl").mkdir()
        (self.d / "x509crl/ike-manager.pem").write_text(db["crl"])
        with self.assertRaises(ValueError):
            m["check_version"](before, self.d)
        later = m["crl_of"](db).next_update_utc
        m["refresh"](db, later)
        self.assertEqual(len(m["crl_of"](db)), 1)
        self.assertEqual(m["number"](m["crl_of"](db)), 3)
        m["check_version"](db, self.d, now=later)

    def test_audit(self):
        with patch.object(m["syslog"], "syslog") as output:
            m["audit"](
                {"op": "export", "name": "Phone", "password": "PRIVATE"},
                {"data": "PRIVATE", "password": "PRIVATE"},
            )
            m["audit"](
                {"op": "refresh"},
                {"error": "PRIVATE", "failure": "TimeoutExpired", "loaded": False},
            )
            m["audit"]({"op": "bad\nPRIVATE"}, {"error": "PRIVATE"})
            records = str(output.call_args_list)
            self.assertNotIn("PRIVATE", records)
            self.assertIn("device=Phone", records)
            self.assertIn("result=failed loaded=no reason=TimeoutExpired", records)

    def test_refresh_guard(self):
        db = self.state()
        path = self.home / "state.json"
        self.assertEqual(self.call("refresh"), {"ok": True})
        self.assertEqual(db, self.state())
        signed = m["crl_of"](db)
        with self.assertRaises(ValueError):
            m["check_version"](db, self.d, now=signed.last_update_utc - m["DAY"])
        (self.d / "x509crl").mkdir()
        (self.d / "x509crl/ike-manager.pem").write_text(db["crl"])
        del db["crl"]
        m["refresh"](db, signed.last_update_utc + m["DAY"])
        with self.assertRaises(ValueError):
            m["check_version"](db, self.d, now=signed.last_update_utc + m["DAY"])
        path.write_bytes(b"{")
        with self.assertRaises(ValueError):
            self.call("refresh")
        self.assertEqual(path.read_bytes(), b"{")

    def test_lifecycle(self):
        r = self.issue("Phone")
        p = plistlib.loads(base64.b64decode(r["data"]))["PayloadContent"][1]
        self.assertNotIn("Password", p)
        self.assertTrue(r["password"].isalnum() and len(r["password"]) == 26)
        leaf = pkcs12.load_key_and_certificates(
            p["PayloadContent"], r["password"].encode()
        )[1]
        if sys.platform == "darwin" and shutil.which("swift"):
            subprocess.run(
                ["swift", "tests/apple.swift"], input=json.dumps(r).encode(), check=True
            )
        args = dict(name="Phone", serial=format(leaf.serial_number, "X"))
        with self.assertRaises(ValueError):
            self.issue("Phone")
        with self.assertRaises(ValueError):
            self.call("delete", **args)
        with self.assertRaises(ValueError):
            self.call("revoke", name="Phone", serial="BAD")
        r = self.call("export", format="p12", **args)
        self.assertEqual(
            pkcs12.load_key_and_certificates(
                base64.b64decode(r["data"]), r["password"].encode()
            )[1],
            leaf,
        )
        self.call("revoke", **args)
        with self.assertRaises(ValueError):
            self.call("export", format="p12", **args)
        self.call("delete", **args)
        self.assertEqual(len(m["crl_of"](self.state())), 1)
        b = self.call("backup")
        f = self.d / "data.enc"
        f.write_bytes(base64.b64decode(b["data"]))
        orig = self.call("list")
        self.home = self.d / "restore"
        with self.assertRaises(InvalidTag):
            self.call("restore", source=f, password=base64.b64encode(bytes(32)))
        self.assertFalse((self.home / "state.json").exists())
        self.call("restore", source=f, password=b["password"])
        self.assertEqual(self.call("list")["fingerprint"], orig["fingerprint"])
        self.assertEqual(len(m["crl_of"](self.state())), 1)

    def test_import(self):
        self.issue("Old")
        self.issue("Lost")
        self.issue("Blocked")
        self.call(
            "revoke", name="Blocked", serial=self.call("list")["clients"][2]["serial"]
        )
        db = self.state()
        orig = self.call("list")
        if shutil.which("certutil") and shutil.which("pk12util"):
            nss = self.d / "nss"
            nss.mkdir()
            dest = "sql:" + str(nss)
            subprocess.run(
                ["certutil", "-N", "--empty-password", "-d", dest], check=True
            )
            for name, row in [
                (m["CA"], db["ca"]),
                (self.host, db["server"]),
                *db["clients"].items(),
            ]:
                key, cert = m["pair"](row)
                f = self.d / "in.p12"
                f.write_bytes(
                    pkcs12.serialize_key_and_certificates(
                        name.encode(),
                        key,
                        cert,
                        None,
                        m["ser"].BestAvailableEncryption(b"test-only"),
                    )
                )
                subprocess.run(
                    ["pk12util", "-i", str(f), "-d", dest, "-K", "", "-W", "test-only"],
                    check=True,
                )
            crl = self.d / "test.der"
            crl.write_bytes(m["crl_of"](db).public_bytes(m["ser"].Encoding.DER))
            db = runpy.run_path("tools/nss_bundle.py")["convert"](
                nss, self.host, crl, m["CA"], None, ["Lost"]
            )
            print("NSS roundtrip OK")
        else:
            del db["clients"]["Lost"]["key"]
        self.home = self.d / "target"
        f = self.d / "source"
        f.write_text(json.dumps(db))
        preview = self.call("preview", source=f)
        with self.assertRaises(ValueError):
            self.call("import", source=f, digest="invalid")
        self.call("import", source=f, digest=preview["digest"])
        with self.assertRaises(ValueError):
            self.call("init", host=self.host)
        current = self.call("list")
        self.assertEqual(current["fingerprint"], orig["fingerprint"])
        rows = {c["name"]: c for c in current["clients"]}
        self.assertFalse(rows["Lost"]["exportable"])
        self.assertTrue(rows["Blocked"]["revoked"])
        self.assertEqual(rows["Old"], orig["clients"][0])
        self.assertEqual(
            self.state()["clients"]["Old"]["cert"], db["clients"]["Old"]["cert"]
        )


if __name__ == "__main__":
    unittest.main()
