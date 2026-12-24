import json
import runpy
import subprocess
import unittest
from unittest.mock import patch

s = runpy.run_path("root/usr/libexec/ike-manager/sessions")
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
        row, = s["parse"](X+V2, "v2")
        self.assertEqual((row["name"], row["peer"], row["ip"], row["age"]),
                         ("Phone", "192.0.2.2", "10.218.12.1", 4))
        self.assertEqual((row["rx"], row["tx"], row["pending"]), (123, 456, False))
        x, = s["parse"](X+V2, "compat")
        self.assertEqual(x["name"], "Alice")

    def test_pending_and_teardown(self):
        for raw in (V2.replace("INSTALLED", "DELETING"), V2.replace("ESTABLISHED", "DELETING"),
                    V2.replace("27103", "17"), V2.split("  im-net")[0]):
            self.assertFalse(s["parse"](raw, "v2"))
        for raw in (V2.replace("123 bytes", "0 bytes"),
                    V2.replace("  im-net", "  active:  IKE_DPD\n  im-net")):
            self.assertTrue(s["parse"](raw, "v2")[0]["pending"])

    def test_transport_without_ppp(self):
        raw = X.replace("im-xauth", "im-l2tp").replace("27102", "27101")
        result = subprocess.check_output(
            ["ucode", "root/usr/libexec/ike-manager/parse-sa.uc", "compat"],
            input=raw.encode(), timeout=4)
        self.assertFalse(json.loads(result)["rows"])

    def test_stale(self):
        with patch.dict(s["disconnect"].__globals__, read=lambda group: s["parse"](V2, group)):
            for group, token in [("v2", "i-8-aaaaaaaaaaaaaaaa"), ("compat", "i-8-0123456789abcdef"),
                                 ("compat", "p-123-12"), ("v2", "invalid")]:
                self.assertIn("error", s["disconnect"](group, token))


if __name__ == "__main__":
    unittest.main()
