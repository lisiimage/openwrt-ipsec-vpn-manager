"""OpenSSL and Python interoperability with generated, non-production data."""
import base64
import json
import os
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import patch
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

app = runpy.run_path("root/usr/libexec/ike-manager/archive.py")
BIN = Path("dist/ike-archive").resolve()
HEADER = app["HEADER"]
RAW = b'{"pki":null,"config":{"v2":false}}'


def invoke(op, data):
    return subprocess.run([BIN, op], input=data, capture_output=True, timeout=15)


class Interop(unittest.TestCase):
    def test_both_directions(self):
        for data in (RAW, os.urandom(8192), os.urandom(16385)):
            sealed = invoke("seal", data)
            self.assertEqual(sealed.returncode, 0)
            self.assertFalse(sealed.stderr)
            key, blob = sealed.stdout[:32], sealed.stdout[32:]
            self.assertTrue(blob.startswith(HEADER))
            body = blob[len(HEADER):]
            self.assertTrue(AESGCM(key).decrypt(body[:12], body[12:], HEADER) == data)
            for aad, prefix in [(HEADER, HEADER), (b"ike-pki-v1", b"")]:
                iv = os.urandom(12)
                archive = prefix + iv + AESGCM(key).encrypt(iv, data, aad)
                result = invoke("open", key + archive)
                self.assertEqual(result.returncode, 0)
                self.assertTrue(result.stdout == data)

    def test_no_unauthenticated_output(self):
        good = invoke("seal", RAW).stdout
        for i in (0, 32, 32 + len(HEADER), -17, -1):
            changed = bytearray(good)
            changed[i] ^= 1
            rejected = invoke("open", changed)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertFalse(rejected.stdout or rejected.stderr)
        for data in (b"", good[:32], good[:-1], good + b"X"):
            result = invoke("open", data)
            self.assertTrue(result.returncode and not result.stdout)

    def test_archive_adapter(self):
        enc, dec = app["encrypt"], app["decrypt"]
        db, config = {"host": "vpn.example.test"}, app["C"]["EMPTY"]
        old, old_key = enc(db, config)
        with patch.dict(enc.__globals__, NATIVE=BIN):
            self.assertTrue(dec(old, old_key) == (db, config))
            new, new_key = enc(db, config)
            late, late_key = enc(db, config)
            self.assertNotEqual(new, late)
            self.assertTrue(new_key != late_key)
            iv = os.urandom(12)
            legacy = iv + AESGCM(base64.b64decode(old_key)).encrypt(iv, json.dumps(db).encode(), b"ike-pki-v1")
            self.assertTrue(dec(legacy, old_key) == (db, config))
            with self.assertRaises(app["C"]["Problem"]):
                dec(new, late_key)
        self.assertTrue(dec(new, new_key) == (db, config))

    def test_limit(self):
        max_plain = app["LIMIT"] - len(HEADER) - 28
        result = invoke("seal", b"x" * max_plain)
        self.assertEqual(len(result.stdout), 32 + app["LIMIT"])
        self.assertEqual(len(invoke("open", result.stdout).stdout), max_plain)
        bad = invoke("seal", b"x" * (max_plain + 1))
        self.assertTrue(bad.returncode and not bad.stdout)


if __name__ == "__main__":
    unittest.main()
