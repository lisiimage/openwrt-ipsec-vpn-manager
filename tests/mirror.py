"""No network, real tokens or changes to a registry."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import mirror


class Registry(unittest.TestCase):
    def test_conflict(self):
        with patch.object(mirror, "fetch", return_value=b"old"), self.assertRaises(ValueError):
            mirror.sync("https://invalid.test", b"new", "test")

    def test_present(self):
        with patch.object(mirror, "fetch", return_value=b"same"), patch.object(
                mirror.urllib.request, "build_opener") as opener:
            mirror.sync("https://invalid.test", b"same", "test")
            opener.assert_not_called()

    def test_upload_and_anonymous_readback(self):
        with patch.object(mirror, "fetch", side_effect=[None, b"same"]) as get, patch.object(
                mirror.urllib.request, "build_opener") as opener, patch.object(mirror.time, "sleep"):
            send = opener.return_value.open
            send.return_value.__enter__.return_value.status = 201
            mirror.sync("https://invalid.test", b"same", "test")
            req = send.call_args.args[0]
            self.assertEqual((req.method, req.data), ("PUT", b"same"))
            self.assertEqual(get.call_count, 2)

    def test_wrong_readback(self):
        with patch.object(mirror, "fetch", side_effect=[None, b"wrong"]), patch.object(
                mirror.urllib.request, "build_opener") as opener, patch.object(mirror.time, "sleep"):
            opener.return_value.open.return_value.__enter__.return_value.status = 201
            with self.assertRaises(ValueError):
                mirror.sync("https://invalid.test", b"same", "test")


if __name__ == "__main__":
    unittest.main()
