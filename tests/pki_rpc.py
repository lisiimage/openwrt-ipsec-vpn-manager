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
        for name in ("runtime.uc", "pki.uc", "identity.uc", "compat.uc", "transfers.uc"):
            source = Path("root/usr/libexec/ike-manager") / name
            text = source.read_text().replace("/etc/ike-manager", str(cls.home))
            text = text.replace("/etc/swanctl/", str(d / "swan") + "/")
            text = text.replace("/var/run/ike-pki.pending", str(d / "pending"))
            text = text.replace("/usr/sbin/swanctl", str(d / "swanctl"))
            text = text.replace("/tmp/ike-pki-import", str(d / "import"))
            (lib / name).write_text(text)
        for kind in ("x509ca", "x509crl", "private", "x509"):
            (d / "swan" / kind).mkdir(parents=True)
        (d / "swanctl").write_text("""#!/bin/sh
case "$1" in
    --load-creds)
        echo "$*" >> "$LAB/loads"
        [ ! -f "$LAB/fault" ];;
    --flush-certs) [ "$3" = x509_crl ];;
    --list-certs)
        if [ "$3" = x509 ]; then
            echo '  subject:  "CN=IKEv2 VPN CA"'
            exit 0
        fi
        /bin/cat "$LAB/swan/x509crl/ike-manager.pem"
        if [ -f "$LAB/stale" ]; then /bin/cat "$LAB/stale"; fi;;
    *) exit 2;;
esac
""")
        (d / "swanctl").chmod(0o700)
        shutil.copy("dist/ike-crypto", lib)
        shutil.copy("dist/ike-archive", lib)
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

    def setUp(self):
        self.addCleanup(self.state.write_bytes, self.initial)
        self.swan = self.base / "swan"
        self.crl = self.swan / "x509crl/ike-manager.pem"
        self.pending = self.base / "pending"
        for name in ("pending", "fault", "stale"):
            (self.base / name).unlink(missing_ok=True)
        self.crl.unlink(missing_ok=True)

    def test_maintenance(self):
        script = Path("root/usr/libexec/ike-manager/maintain").read_text().split("retry=30", 1)[0]
        script = script.replace("/usr/libexec/", str(self.base) + "/")
        script = script.replace("/usr/sbin/ike-pki", "/bin/false")
        env = dict(self.env, PATH=str(self.base) + ":/usr/bin:/bin")

        def refresh():
            return subprocess.run(["/bin/sh", "-c", script + "refresh_crl"], env=env,
                                  capture_output=True, timeout=20).returncode

        (self.base / "fault").touch()
        self.assertNotEqual(refresh(), 0)
        self.assertTrue(self.pending.exists())
        (self.base / "fault").unlink()
        self.assertEqual(refresh(), 0)
        self.assertFalse(self.pending.exists())

    def test_publication_retry(self):
        live = self.expected["clients"][0]
        args = dict(name=live["name"], serial=live["serial"])
        fault = self.base / "fault"
        fault.touch()
        result = self.call("revoke", **args)
        self.assertFalse(result["loaded"])
        self.assertTrue(self.pending.exists())
        self.assertTrue(self.call("list")["clients"][0]["revoked"])
        self.assertIn("error", self.call("export", format="p12", **args))
        self.assertIn("error", self.call("renew", format="p12", months=1, **args))
        fault.unlink()
        stale = self.base / "stale"
        stale.write_text(json.loads(self.initial)["crl"])
        self.assertFalse(self.call("refresh")["loaded"])
        self.assertTrue(self.pending.exists())
        stale.unlink()
        committed = self.state.read_bytes()
        retry = self.call("refresh")
        self.assertTrue(retry["loaded"])
        self.assertFalse(self.pending.exists())
        self.assertEqual(retry["crlNumber"], result["crlNumber"])
        self.assertEqual(self.call("revoke", **args)["crlNumber"], result["crlNumber"])
        self.assertEqual(self.state.read_bytes(), committed)
        published = self.crl.read_bytes()
        self.state.write_bytes(self.initial)
        self.assertIn("error", self.call("refresh"))
        self.assertEqual(self.crl.read_bytes(), published)

    def test_renewal(self):
        live = self.expected["clients"][0]
        args = dict(name=live["name"], serial=live["serial"], months=6, format="p12")
        self.assertIn("error", self.call("renew", **dict(args, format="wrong")))
        self.assertEqual(self.state.read_bytes(), self.initial)
        (self.base / "fault").touch()
        result = self.call("renew", **args)
        self.assertFalse(result["loaded"])
        self.assertNotIn("password", result)
        self.assertNotIn("data", result)
        (self.base / "fault").unlink()
        self.assertTrue(self.call("refresh")["loaded"])
        db = json.loads(self.state.read_bytes())
        crl = pki["crl_of"](db)
        self.assertIsNotNone(crl.get_revoked_certificate_by_serial_number(int(live["serial"], 16)))
        self.assertEqual(len(crl), 2)
        self.assertIn("error", self.call("renew", **args))
        new = self.call("list")["clients"][0]
        self.assertNotEqual(new["serial"], live["serial"])
        self.assertIn("data", self.call("export", name=new["name"], serial=new["serial"], format="p12"))

    def test_incomplete_crl(self):
        db = json.loads(self.initial)
        self.crl.write_text(db["crl"])
        now = pki["dt"].datetime.now(pki["dt"].timezone.utc)
        key, ca = pki["pair"](db["ca"])
        x509 = pki["x509"]
        for number in (2, 3):
            signed = (x509.CertificateRevocationListBuilder().issuer_name(ca.subject)
                      .last_update(now).next_update(now + pki["DAY"])
                      .add_extension(x509.CRLNumber(number), False)
                      .sign(key, pki["SHA"]))
            db["crl"] = signed.public_bytes(pki["PEM"]).decode()
            self.state.write_text(json.dumps(db))
            self.assertIn("error", self.call("refresh"))
            self.assertEqual(self.crl.read_text(), json.loads(self.initial)["crl"])

    def test_scheduled_rotation(self):
        db = json.loads(self.initial)
        now = pki["dt"].datetime.now(pki["dt"].timezone.utc)
        key, ca = pki["pair"](db["ca"])
        x509 = pki["x509"]
        short = (x509.CertificateRevocationListBuilder().issuer_name(ca.subject)
                 .last_update(now).next_update(now + pki["DAY"])
                 .add_extension(x509.CRLNumber(1), False)
                 .add_revoked_certificate(next(iter(pki["crl_of"](db))))
                 .sign(key, pki["SHA"]))
        db["crl"] = short.public_bytes(pki["PEM"]).decode()
        self.state.write_text(json.dumps(db))
        self.crl.write_text(db["crl"])
        result = self.call("refresh")
        self.assertTrue(result["renewed"] and result["loaded"])
        self.assertEqual(result["crlNumber"], 2)
        self.assertTrue(self.call("list")["clients"][1]["revoked"])
        self.assertEqual(self.call("refresh")["crlNumber"], 2)

    def test_cached_ca_replacement(self):
        self.state.unlink()
        (self.swan / "x509ca/ike-manager.pem").unlink(missing_ok=True)
        loads = self.base / "loads"
        loads.write_text("")
        self.assertTrue(self.call("init", host="vpn.example.test")["loaded"])
        self.assertTrue(self.call("refresh")["loaded"])
        self.assertEqual(loads.read_text().splitlines(), [
            "--load-creds --noprompt --clear",
            "--load-creds --noprompt",
        ])

    def test_host_and_import(self):
        self.state.unlink()
        for host in ("10.0.0.1", "127.0.0.1", "bad..example", "example", "256.1.1.1"):
            self.assertIn("error", self.call("init", host=host))
        self.assertTrue(self.call("init", host="vpn.example.test")["loaded"])
        listing = self.call("list")
        self.assertIn("error", self.call("init", host="other.example.test"))
        self.assertIn("error", self.call("server", host="11.22.33.44", serial="BAD", months=6))
        self.assertTrue(self.call("server", host="11.22.33.44", serial=listing["serverSerial"], months=6)["loaded"])
        db = json.loads(self.state.read_bytes())
        pki["validate"](db, pki["dt"].datetime.now(pki["dt"].timezone.utc))
        self.assertEqual(self.call("list")["fingerprint"], listing["fingerprint"])
        self.state.unlink()
        self.crl.unlink()
        folder = self.base / "import"
        folder.mkdir(mode=0o700)
        bundle = folder / "bundle"
        bundle.write_bytes(self.initial)
        bundle.chmod(0o644)
        self.assertIn("error", self.call("inspect"))
        bundle.chmod(0o600)
        preview = self.call("inspect")
        self.assertEqual(preview["fingerprint"], self.expected["fingerprint"])
        self.assertIn("error", self.call("apply", digest="bad"))
        self.assertFalse(self.state.exists())
        invalid = json.loads(self.initial)
        invalid["host"] = "mismatch.example.test"
        bundle.write_text(json.dumps(invalid))
        self.assertIn("error", self.call("inspect"))
        invalid = json.loads(self.initial)
        invalid["clients"]["Wrong"] = invalid["clients"].pop("Tablet_1")
        bundle.write_text(json.dumps(invalid))
        self.assertIn("error", self.call("inspect"))
        bundle.write_bytes(self.initial)
        self.assertIn("digest", self.call("apply", digest=preview["digest"]))
        self.assertEqual(self.call("list")["clients"], self.expected["clients"])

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
