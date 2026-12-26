"""Setup RPC tests. Replace all state paths and service commands before invoking."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
import rpc


class Wizard(unittest.TestCase):
    def setUp(self):
        rpc.RPC.setUp(self)
        self.setup = self.rpc.with_name("ike.setup")
        shutil.copy(rpc.BASE / "rpcd/ike.setup", self.setup)
        # archive.py locates ike-pki relative to the installed usr directory.
        for name in ("transfers.uc", "archive.py", "compat.py"):
            path = self.lib / name
            text = path.read_text()
            for old, new in [("/etc/ike-manager", "home"), ("/var/run/ike-transfers", "cache"),
                             ("/var/run/ike-compat", "run"), ("/etc/swanctl", "swan"),
                             ("/etc/init.d", "bin"), ("/usr/share/nftables.d/chain-pre", "rules")]:
                text = text.replace(old, str(self.lab / new))
            if name == "archive.py":
                text = text.replace('BASE = Path(__file__).resolve().parents[2]',
                                    'BASE = Path(' + repr(str(self.lab / "usr")) + ')')
                (self.lab / "usr/sbin").mkdir(parents=True)
                (self.lab / "usr/libexec").symlink_to(self.lab, target_is_directory=True)
                shutil.copy(rpc.BASE.parent / "sbin/ike-pki", self.lab / "usr/sbin/ike-pki")
            path.write_text(text)
        compat = self.lib / "compat.uc"
        compat.write_text(compat.read_text().replace("/etc/swanctl/", str(self.lab / "swan") + "/"))
        self.cache = self.lab / "cache"
        if os.environ.get("TEST_NATIVE_ARCHIVE") == "1":
            shutil.copy("dist/ike-archive", self.lib / "ike-archive")

    def call(self, op, **data):
        args = [self.setup, "list"] if op == "list" else [self.setup, "call", op]
        p = subprocess.run(args, env=self.env, input=json.dumps(data), capture_output=True,
                           text=True, timeout=15, check=True)
        return json.loads(p.stdout)

    def test_contract_and_status(self):
        self.assertEqual(set(self.call("list")), {"status","save","backup","begin","append",
                                                 "read","preview","restore","discard"})
        result = self.call("status")
        self.assertFalse(result["configured"])
        self.assertFalse(result["initialized"])
        self.assertIn("error", self.call("retire"))
        self.assertIn("error", self.call("backup"))

    def test_chunk_boundaries(self):
        token = self.call("begin")["token"]
        self.assertEqual(len(token), 48)
        path = self.cache / token
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        data = os.urandom(12288)
        encoded = base64.b64encode(data).decode()
        self.assertEqual(self.call("append", token=token, data=encoded, offset=0), {"ok": True})
        self.assertEqual(self.call("read", token=token, offset=0)["data"], encoded)
        for offset, value in [(0, encoded), (12288, "***"), (12288, ""), (12288, encoded + "AAAA")]:
            self.assertIn("error", self.call("append", token=token, data=value, offset=offset))
        self.assertEqual(path.read_bytes(), data)
        self.assertIn("error", self.call("read", token="../bad", offset=0))
        self.assertEqual(self.call("discard", token=token), {"ok": True})
        self.assertIn("error", self.call("read", token=token, offset=0))

    def test_quota(self):
        tokens = [self.call("begin")["token"] for _ in range(8)]
        self.assertIn("error", self.call("begin"))
        os.utime(self.cache / tokens[0], (1, 1))
        self.assertIn("token", self.call("begin"))
        self.assertFalse((self.cache / tokens[0]).exists())
        target = self.cache / tokens[1]
        with target.open("wb") as f:
            f.truncate(16777216)
        self.assertIn("error", self.call("append", token=tokens[1], data="YQ==", offset=16777216))
        target.unlink()
        target.symlink_to(self.home / "lock")
        self.assertIn("error", self.call("discard", token=tokens[1]))
        self.assertTrue(target.is_symlink())

    def test_backup_rejects_helper_failure(self):
        self.state.write_text(json.dumps(dict(users={}, psk=rpc.SECRET)))
        helper = self.lib / "ike-archive"
        for code in (0, 1):
            helper.write_text("#!/bin/sh\nprintf invalid\nexit %d\n" % code)
            helper.chmod(0o700)
            result = self.call("backup")
            self.assertIn("error", result)
            self.assertNotIn(rpc.SECRET, str(result))
            self.assertFalse(list(self.cache.iterdir()))

    @unittest.skipUnless(os.environ.get("TEST_NATIVE_ARCHIVE") == "1", "native binary required")
    def test_large_native_backup(self):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        db = dict(label="合成数据", value="x" * (4 * 1024 * 1024 + 1))
        (self.home / "state.json").write_text(json.dumps(db))
        response = self.call("backup")
        path = self.cache / response["token"]
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        data = path.read_bytes()
        self.assertEqual(len(data), response["size"])
        header = b"IPSEC-MANAGER\x00\x02"
        self.assertTrue(data.startswith(header))
        body = data[len(header):]
        aes = AESGCM(base64.b64decode(response["password"]))
        plain = aes.decrypt(body[:12], body[12:], header)
        self.assertTrue(json.loads(plain)["pki"] == db)

    def test_retire_rollback(self):
        (self.lib / "archive.py").unlink()
        token = self.call("begin")["token"]
        path = self.lab / "swan/private/ike-manager.pem"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"synthetic credential")
        other = path.with_name("other.pem")
        other.write_bytes(b"unrelated")
        self.state.write_text(json.dumps(dict(users={})))
        cmd = self.lab / "bin/swanctl"
        cmd.write_text("#!/bin/sh\nif [ -f $LAB/fault ]; then /bin/rm $LAB/fault; exit 1; fi\n")
        (self.lab / "fault").touch()
        def retire():
            return subprocess.run([self.setup, "retire"], env=self.env, capture_output=True, timeout=10)
        self.assertNotEqual(retire().returncode, 0)
        self.assertEqual(path.read_bytes(), b"synthetic credential")
        self.assertEqual(retire().returncode, 0)
        self.assertFalse(path.exists())
        self.assertTrue(self.state.exists())
        self.assertFalse((self.cache / token).exists())
        self.assertEqual(other.read_bytes(), b"unrelated")

    def test_config_rollback(self):
        (self.lib / "archive.py").unlink()
        cfg = dict(self.cfg, v2=False, host="", out="", lan="", home=False, internet=False,
                   pool="10.218.12.0/24", name="Lab", password=rpc.SECRET, profile="")
        (self.lab / "fault").touch()
        self.assertIn("error", self.call("save", **cfg))
        self.assertFalse(self.state.exists())
        trace = (self.lab / "trace").read_text()
        self.assertIn("ike-compat disable", trace)
        self.assertNotIn(rpc.SECRET, trace)
        self.assertEqual(self.call("save", **cfg), {"ok": True})
        original = self.state.read_bytes()
        (self.lab / "fault").touch()
        self.assertIn("error", self.call("save", **dict(cfg, name="", xauth=False)))
        self.assertEqual(self.state.read_bytes(), original)

    @unittest.skipUnless(os.environ.get("TEST_NATIVE_ARCHIVE") == "1", "native binary required")
    def test_backup_and_restore(self):
        if os.environ.get("TEST_NATIVE_ARCHIVE") == "1":
            (self.lib / "archive.py").unlink()
        cfg = dict(self.cfg, v2=False, host="", out="", lan="", home=False, internet=False,
                   pool="10.218.12.0/24", name="Lab", password=rpc.SECRET, profile="")
        self.assertEqual(self.call("save", **cfg), {"ok": True})
        saved = json.loads(self.state.read_text())
        status = self.call("status")
        self.assertEqual(status["accounts"], 1)
        self.assertNotIn(rpc.SECRET, json.dumps(status))
        archive = self.call("backup")
        self.assertIn("password", archive)
        token = archive["token"]
        raw = self.call("read", token=token, offset=0)["data"]
        self.assertNotIn(rpc.SECRET.encode(), base64.b64decode(raw))
        self.assertIn("error", self.call("preview", token=token, key=archive["password"]))
        self.state.unlink()
        self.assertIn("error", self.call("preview", token=token, key="wrong"))
        preview = self.call("preview", token=token, key=archive["password"])
        self.assertIn("digest", preview)
        self.assertIn("error", self.call("restore", token=token, key=archive["password"], digest="bad"))
        self.assertFalse(self.state.exists())
        (self.lab / "fault").touch()
        self.assertIn("error", self.call("restore", token=token, key=archive["password"], digest=preview["digest"]))
        self.assertFalse(self.state.exists())
        self.assertTrue((self.cache / token).is_file())
        answer = self.call("restore", token=token, key=archive["password"], digest=preview["digest"])
        self.assertTrue(answer["ok"])
        self.assertEqual(json.loads(self.state.read_text()), saved)
        self.assertFalse((self.cache / token).exists())
        self.assertNotIn(archive["password"], (self.lab / "trace").read_text())


if __name__ == "__main__":
    unittest.main()
