"""Run the PKI suite with the native helper and check mixed upgrades."""
import datetime as dt
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import pki

BIN = Path("dist/ike-crypto").resolve()
app = pki.m["handle"].__globals__


class Native(pki.Lab):
    def setUp(self):
        self.assertTrue(BIN.is_file())
        backend = patch.dict(app, CRYPTO=BIN)
        backend.start()
        self.addCleanup(backend.stop)
        super().setUp()


class Mixed(unittest.TestCase):
    def test_alternating_crl(self):
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        end = now + 10 * app["DAY"]
        legacy = BIN.with_name("absent-helper")
        self.assertFalse(legacy.exists())
        self.assertTrue(BIN.is_file())
        for first, second in ((legacy, BIN), (BIN, legacy)):
            with patch.dict(app, CRYPTO=first):
                db = dict(ca=app["generate"](app["CA"], now, end))
                app["refresh"](db, now, 42)
            key, ca = app["pair"](db["ca"])
            with patch.dict(app, CRYPTO=second):
                leaf = app["generate"]("Device_1", now, end, (key, ca))
                _, cert = app["pair"](leaf)
                cert.verify_directly_issued_by(ca)
                app["refresh"](db, now, cert.serial_number)
            with patch.dict(app, CRYPTO=first):
                app["refresh"](db, now + app["DAY"])
            crl = app["crl_of"](db)
            self.assertTrue(crl.is_signature_valid(ca.public_key()))
            self.assertEqual(app["number"](crl), 3)
            self.assertEqual([r.serial_number for r in crl], [42, cert.serial_number])
            ext = app["x509"]
            self.assertEqual(crl.extensions.get_extension_for_class(ext.AuthorityKeyIdentifier).value.key_identifier,
                             ca.extensions.get_extension_for_class(ext.SubjectKeyIdentifier).value.digest)

    def test_reject_invalid_input(self):
        for op, data in (("ca", b"missing terminator"), ("p12", b"bad\0"),
                         ("server", b"invalid,extension\0" + b"500\0" + b"700\0"),
                         ("crl", bytes(16 * 1024 * 1024 + 1))):
            r = subprocess.run([BIN, op], input=data, capture_output=True, timeout=15)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(r.stdout or r.stderr)


if __name__ == "__main__":
    unittest.main()
