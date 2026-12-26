"""Synthetic v3.4.0-r1 service configuration and account-scope checks."""
import hashlib
import itertools
import json
import runpy
from pathlib import Path
import unittest
import subprocess
from unittest.mock import patch

helper = Path("root/usr/libexec/ike-manager/compat.py")
app = runpy.run_path("tests/compat_support.py" if helper.exists() else "root/usr/libexec/rpcd/ike.compat")


def cases():
    for v2, l2tp, xauth, legacy, numeric, custom in itertools.product((False, True), repeat=6):
        cfg = dict(app["EMPTY"], v2=v2, l2tp=l2tp, xauth=xauth, address="192.0.2.1",
                   host="198.51.100.1" if numeric else "vpn.example.test",
                   dns="192.0.2.53", psk="Example_" * 4, profile=dict(legacy=legacy))
        if custom:
            cfg["profile"].update(first="10.218.12.5", last="10.218.12.31", extra="192.0.2.9")
        for i, (l, x) in enumerate(itertools.product((False, True), repeat=2)):
            cfg["users"][f"Demo-{i}"] = dict(l2tp=l, xauth=x, password=f"Sample+1234:{i}")
        yield cfg


class Config(unittest.TestCase):
    def test_credentials(self):
        cfg = list(cases())[-1]
        real = subprocess.run
        with patch.object(subprocess, "run", wraps=real) as run:
            app["service_config"](cfg)
            args = run.call_args
            self.assertNotIn(cfg["psk"], str(args.args))
            self.assertNotIn("Demo-0", json.loads(args.kwargs["input"])["config"]["users"])
            app["service_config"](dict(cfg, xauth=False, l2tp=False))
            clean = json.loads(run.call_args.kwargs["input"])["config"]
            self.assertNotIn("users", clean)
            self.assertNotIn("psk", clean)

    def test_missing_files(self):
        cfg = dict(list(cases())[-1], v2=False)
        result = subprocess.CompletedProcess([], 0, stdout=b'{"swan":"partial","ppp":{}}')
        with patch.object(subprocess, "run", return_value=result), self.assertRaises(app["Problem"]):
            app["service_config"](cfg)

    def test_max_users(self):
        cfg = list(cases())[-1]
        cfg["users"] = {f"User{i}": dict(password="Z" * 96, xauth=True, l2tp=True)
                        for i in range(128)}
        conf, ppp = app["service_config"](cfg)
        self.assertEqual(conf.count(" xauth-im-"), 128)
        self.assertEqual(len(ppp["chap"].splitlines()), 128)
        self.assertEqual(ppp, app["ppp"](dict(cfg, lpool="10.218.10.0/255.255.255.0")))

    def test_v3_parity(self):
        digest = hashlib.sha256()
        for c in cases():
            ppp = app["ppp"](c)
            if ppp:
                ppp["options"] = ppp["options"].replace("/ppp-up.uc", "/sessions")
            digest.update(json.dumps([app["swan"](c), ppp], sort_keys=True).encode())
        self.assertEqual(digest.hexdigest(), "3b270e4b893c4487b5760d3997f451a266ead8385bf0bc52f8a17073b239aa4f")


if __name__ == "__main__":
    unittest.main()
