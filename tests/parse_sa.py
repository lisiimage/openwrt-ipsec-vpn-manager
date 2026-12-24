"""Differential test on OpenWrt, without touching live sessions."""
import json
import os
import shutil
import runpy
import tempfile
from pathlib import Path
from unittest.mock import patch
import subprocess
import unittest
from sessions import V2, X
from v3_parser import parse as reference

PARSER = "root/usr/libexec/ike-manager/parse-sa.uc"


def parse(raw, group):
    result = subprocess.run(["ucode", PARSER, group], input=raw, text=True,
                            capture_output=True, timeout=4)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


class Parser(unittest.TestCase):
    def test_parity(self):
        second = V2.replace("#8", "#81").replace("0123456789abcdef", "a" * 16)
        for raw in ("", V2, X, V2 + second + X, V2.replace("123 bytes", "0 bytes"),
                    V2.replace("  im-net", "  active: IKE_DPD\n  im-net"),
                    V2.replace("INSTALLED", "DELETING"), V2.replace("27103", "22"),
                    V2.replace("4s ago", "0s ago"), V2.split("  im-net")[0],
                    V2 + V2[V2.index("  im-net"):], X.replace("XAuth", "Missing")):
            for group in ("v2", "compat"):
                with self.subTest(group=group, raw=raw):
                    self.assertEqual(parse(raw, group), dict(rows=reference(raw, group), peers=[]))

    def test_large_input(self):
        self.assertEqual(len(parse(V2 * 300, "v2")["rows"]), 300)
        with self.assertRaises(RuntimeError):
            parse(" " * 4194305, "v2")

    def test_compat_cli(self):
        compat = runpy.run_path("root/usr/libexec/ike-manager/compat.py")
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, PATH=d, LAB=d):
            lab = Path(d)
            for name in ("ucode", "cat", "cp"):
                (lab / name).symlink_to(shutil.which(name, path="/usr/bin:/bin:/usr/local/bin"))
            fake = lab / "swanctl"
            fake.write_text("""#!/bin/sh
case "$1" in
    --list-sas) cat "$LAB/active" ;;
    --terminate)
        echo "$@" > "$LAB/args"
        cp "$LAB/remaining" "$LAB/active" ;;
    *) exit 1 ;;
esac
""")
            fake.chmod(0o700)
            other = X.replace("#8", "#81").replace("0123456789abcdef", "a" * 16)
            (lab / "active").write_text(X + other)
            (lab / "remaining").write_text(other)
            request = compat["session_request"]
            self.assertEqual(len(request()["rows"]), 2)
            self.assertIn("error", request("i-8-" + "f" * 16))
            self.assertFalse((lab / "args").exists())
            self.assertEqual(request("i-8-0123456789abcdef"), {"ok": True})
            self.assertEqual((lab / "args").read_text().strip(),
                             "--terminate --ike-id 8 --timeout 2 --force")
            self.assertEqual(request()["rows"][0]["token"], "i-81-" + "a" * 16)
            (lab / "active").unlink()
            self.assertIn("error", request())

    def test_transport(self):
        raw = X.replace("im-xauth", "im-l2tp").replace("27102", "27101")
        self.assertEqual(parse(raw + raw, "compat"), dict(rows=[], peers=["192.0.2.2"]))


if __name__ == "__main__":
    unittest.main()
