import json
import os
import tempfile
from pathlib import Path
import subprocess
import unittest


CLI = Path("root/usr/libexec/ike-manager/sessions").resolve()


def parse(raw, group):
    return json.loads(subprocess.check_output(
        ["ucode", CLI.with_name("parse-sa.uc"), group], input=raw.encode(), timeout=4))["rows"]


V2 = """im-v2: #8, ESTABLISHED, IKEv2, 0123456789abcdef_i abcdef0123456789_r*
  remote 'Phone' @ 192.0.2.2[4500] [10.218.12.1]
  established 4s ago, rekeying in 7200s
  im-net: #4, reqid 27103, INSTALLED, TUNNEL, ESP:AES_GCM_16-256
    in  01231234, 123 bytes, 1 packets
    out 23451234, 456 bytes, 2 packets
"""
X = V2.replace("im-v2", "im-xauth").replace("im-net", "im-xauth").replace(
    "27103", "27102").replace(" [10.", " XAuth: 'Alice' [10.")


class Sessions(unittest.TestCase):
    def test_profiles(self):
        row, = parse(X+V2, "v2")
        self.assertEqual((row["name"], row["peer"], row["ip"], row["age"]),
                         ("Phone", "192.0.2.2", "10.218.12.1", 4))
        self.assertEqual((row["rx"], row["tx"], row["pending"]), (123, 456, False))
        x, = parse(X+V2, "compat")
        self.assertEqual(x["name"], "Alice")

    def test_pending_and_teardown(self):
        for raw in (V2.replace("INSTALLED", "DELETING"), V2.replace("ESTABLISHED", "DELETING"),
                    V2.replace("27103", "17"), V2.split("  im-net")[0]):
            self.assertFalse(parse(raw, "v2"))
        for raw in (V2.replace("123 bytes", "0 bytes"),
                    V2.replace("  im-net", "  active:  IKE_DPD\n  im-net")):
            self.assertTrue(parse(raw, "v2")[0]["pending"])

    def test_transport_without_ppp(self):
        raw = X.replace("im-xauth", "im-l2tp").replace("27102", "27101")
        result = subprocess.check_output(
            ["ucode", "root/usr/libexec/ike-manager/parse-sa.uc", "compat"],
            input=raw.encode(), timeout=4)
        self.assertFalse(json.loads(result)["rows"])

    def invoke(self, script, *args):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "swanctl"
            fake.write_text("#!/bin/sh\n" + script)
            fake.chmod(0o700)
            return json.loads(subprocess.check_output(
                [CLI, *args], env=dict(os.environ, PATH=tmp), timeout=7))

    def test_stale(self):
        for group, token in [("v2", "i-8-aaaaaaaaaaaaaaaa"), ("compat", "i-8-0123456789abcdef"),
                             ("compat", "p-123-12"), ("v2", "invalid")]:
            self.assertIn("error", self.invoke('echo "' + V2 + '"', group, token))

    def test_unavailable(self):
        self.assertEqual(self.invoke("exit 0", "v2"), {"rows": []})
        self.assertIn("error", self.invoke("exit 1", "v2"))
        self.assertIn("error", self.invoke("exec /bin/sleep 15", "v2"))

    def test_oversize(self):
        self.assertIn("error", self.invoke("exec /bin/busybox dd if=/dev/zero bs=65536 count=65", "v2"))

    def test_unconfirmed(self):
        result = self.invoke('echo "' + V2 + '"', "v2", "i-8-0123456789abcdef")
        self.assertIn("未确认", result["error"])


if __name__ == "__main__":
    unittest.main()
