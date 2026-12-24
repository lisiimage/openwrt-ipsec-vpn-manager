"""Exercise the real ucode reload path with a closed, synthetic PATH."""
import os
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

app = runpy.run_path("root/usr/libexec/ike-manager/compat.py")


class Reload(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lab = Path(tmp.name)
        for name in ("ucode", "cat"):
            (self.lab / name).symlink_to(shutil.which(name))
        fake = self.lab / "swanctl"
        fake.write_text("""#!/bin/sh
cd "$LAB" || exit 3
echo "$@" >> commands
case "$1" in
  --load-creds) [ "$2" = --noprompt ] ;;
  --load-pools) [ ! -f fail ] ;;
  --load-conns) exit 0 ;;
  --list-conns) cat connections ;;
  --list-sas) cat active ;;
  --terminate) if [ ! -f stuck ]; then cat remaining > active; fi ;;
  *) exit 2 ;;
esac
""")
        fake.chmod(0o700)
        env = patch.dict(os.environ, LAB=str(self.lab), PATH=str(self.lab))
        env.start()
        self.addCleanup(env.stop)
        self.old = dict(app["EMPTY"], xauth=True, l2tp=True,
                        users={"Demo": dict(xauth=True, l2tp=True, password="sample")})
        self.new = dict(self.old, users={"Demo": dict(xauth=False, l2tp=True, password="sample")})
        (self.lab / "connections").write_text("im-xauth: IKEv1\nim-l2tp: IKEv1\n")
        rest = "im-l2tp: #2, ESTABLISHED\nother-im-xauth: #3, ESTABLISHED\n"
        (self.lab / "active").write_text(rest + "im-xauth: #4, ESTABLISHED\n")
        (self.lab / "remaining").write_text(rest)

    def commands(self):
        return (self.lab / "commands").read_text().splitlines()

    def test_scope(self):
        app["reload_services"](self.new, self.old)
        self.assertEqual(self.commands(), [
            "--load-creds --noprompt", "--load-pools", "--load-conns", "--list-conns",
            "--list-sas", "--terminate --ike-id 4 --timeout 2 --force", "--list-sas"])

    def test_unchanged(self):
        app["reload_services"](self.old, self.old)
        self.assertNotIn("--list-sas", self.commands())

    def test_load_error(self):
        (self.lab / "fail").touch()
        with self.assertRaisesRegex(app["Problem"], "load-pools"):
            app["reload_services"](self.new, self.old)
        self.assertEqual(self.commands()[-1], "--load-pools")

    def test_missing_connection(self):
        (self.lab / "connections").write_text("other-im-xauth: IKEv1\nim-l2tp: IKEv1\n")
        with self.assertRaisesRegex(app["Problem"], "加载不一致"):
            app["reload_services"](self.new, self.old)
        self.assertNotIn("--list-sas", self.commands())

    def test_stuck(self):
        (self.lab / "stuck").touch()
        with self.assertRaisesRegex(app["Problem"], "尚未断开"):
            app["reload_services"](self.new, self.old)

    def test_inventory_failure(self):
        (self.lab / "active").unlink()
        with self.assertRaises(app["Problem"]):
            app["reload_services"](self.new, self.old)
        self.assertEqual(self.commands()[-1], "--list-sas")


if __name__ == "__main__":
    unittest.main()
