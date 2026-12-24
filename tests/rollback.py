"""Fault injection for the fw4 include transaction. Never invoke system fw4."""
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

app = runpy.run_path("root/usr/libexec/ike-manager/compat.py")


class Rollback(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "input/60-ike-compat.nft"
        self.other = self.root / "forward/60-ike-compat.nft"
        app["put"](self.path, "previous\n")
        self.new = dict(input="candidate\n", forward="new\n")
        self.calls = []
        self.fail_at = set()
        ctx = patch.dict(app["apply_rules"].__globals__, RULES=self.root, run=self.fw)
        ctx.start()
        self.addCleanup(ctx.stop)

    def fw(self, cmd, op):
        self.assertEqual(cmd, "fw4")
        self.calls.append((op, self.path.read_text()))
        if len(self.calls) in self.fail_at:
            raise app["Problem"]("injected failure")

    def restored(self):
        self.assertEqual(self.path.read_text(), "previous\n")
        self.assertFalse(self.other.exists())

    def test_check(self):
        self.fail_at = {1}
        with self.assertRaisesRegex(app["Problem"], "injected"):
            app["apply_rules"](self.new)
        self.assertEqual(self.calls, [("check", "candidate\n")])
        self.restored()

    def test_reload(self):
        self.fail_at = {2}
        with self.assertRaisesRegex(app["Problem"], "injected"):
            app["apply_rules"](self.new)
        self.assertEqual(self.calls, [(op, value) for value in ("candidate\n", "previous\n")
                                      for op in ("check", "reload")])
        self.restored()

    def test_recovery_error(self):
        self.fail_at = {2, 4}
        with self.assertRaisesRegex(app["Problem"], "回滚未确认"):
            app["apply_rules"](self.new)
        self.restored()

    def test_partial_write(self):
        def fail(path, data):
            if data == "new\n":
                raise OSError("disk full")
            app["put"](path, data)
        with patch.dict(app["apply_rules"].__globals__, put=fail), self.assertRaises(OSError):
            app["apply_rules"](self.new)
        self.assertFalse(self.calls)
        self.restored()


if __name__ == "__main__":
    unittest.main()
