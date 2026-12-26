"""Compare every chain to the v3.4.0-r1 output digest, including rule order."""
import hashlib
import itertools
import json
import runpy
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

helper = Path("root/usr/libexec/ike-manager/compat.py")
app = runpy.run_path("tests/compat_support.py" if helper.exists() else "root/usr/libexec/rpcd/ike.compat")


def cases():
    for v2, xauth, l2tp in itertools.product((False, True), repeat=3):
        for lan in ("br-lan", "wan0"):
            cfg = dict(app["EMPTY"], address="192.0.2.10", dns="192.0.2.10",
                       out="wan0", v2=v2, xauth=xauth, l2tp=l2tp)
            yield cfg
            yield dict(cfg, out="", dns="192.0.2.11")
            for internet, home in itertools.product((False, True), repeat=2):
                access = dict(lan=lan, internet=internet, home=home)
                yield dict(cfg, access=access)
                if v2:
                    yield dict(cfg, access=access, profile=dict(restrict=True, mss=1280))
                    if internet and home:
                        yield dict(cfg, access=access, profile=dict(
                            proxy=True, restrict=True, mark=4294967295,
                            dnsTargets="8.8.8.8 192.0.2.10 1.1.1.1"))


class Firewall(unittest.TestCase):
    def test_parity(self):
        digest = hashlib.sha256()
        for cfg in cases():
            rules = app["firewall"](cfg)
            digest.update(json.dumps(rules, sort_keys=True).encode())
        self.assertEqual(digest.hexdigest(), "20262cbbdd04e6666292784abcd07b91ea993e9128e48b9f2f46f5cf21ab0b32")

    def test_contract(self):
        cfg = dict(app["EMPTY"], psk="fixture-secret", users={"test": {}})
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, stdout=b'{"input":""}')) as run:
            with self.assertRaises(app["Problem"]):
                app["firewall"](cfg)
            self.assertNotIn("psk", json.loads(run.call_args.kwargs["input"]))
            self.assertNotIn("users", json.loads(run.call_args.kwargs["input"]))


if __name__ == "__main__":
    unittest.main()
