"""Offline integration tests with a disposable App Hub and release tag."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import istore as store


class Update(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()
        self.hub = self.tmp / "hub"
        self.current = store.check(store.ROOT, self.hub)
        self.args = argparse.Namespace(tag=f"v99.0.0-r{self.current[2]+1}", output=self.tmp / "review", tests="模拟测试")
        self.release = dict(tagName=self.args.tag, isDraft=False, isPrerelease=False,
                            url="https://example.org/release", body="模拟更新说明")

    def test_guard(self):
        old = ("4.0.0", 3, 4)
        for bad in [old, ("3.9.9", 9, 5), ("4.0.0", 4, 4), ("4.0.1", 1, 6)]:
            with self.assertRaises(ValueError):
                store.upgrade(old, bad)
        store.upgrade(("4.0.0", 9, 9), ("4.0.0", 10, 10))
        store.upgrade(old, ("4.0.1", 5, 5))
        mk = self.hub / store.APP / store.UI / "version.mk"
        mk.write_text(mk.read_text().replace("PKG_RELEASE:=", "PKG_RELEASE:=9"))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            store.versions(self.hub / store.APP)

    def test_independent_upstream_revisions(self):
        for pkg, revision in ((store.CORE, 5), (store.UI, 3), (store.META, 3)):
            mk = self.hub / store.APP / pkg / "version.mk"
            mk.write_text(f"PKG_VERSION:=4.0.0\nPKG_RELEASE:={revision}\n")
        meta = self.hub / store.APP / store.META / "Makefile"
        meta.write_text(meta.read_text().replace(f"PKG_RELEASE:={self.current[2]}", "PKG_RELEASE:=6"))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            store.versions(self.hub / store.APP)
        prior = store.versions(self.hub / store.APP, upstream=True)
        store.upgrade(prior, ("4.0.0", 7, 7))
        with self.assertRaisesRegex(ValueError, "expected unified"):
            store.upgrade(prior, ("4.0.1", 1, 1))

    def test_installer_mismatch(self):
        (self.tmp / "install.sh").write_text("version=0.0.0-r1\n")
        with patch.object(store, "run"), self.assertRaisesRegex(ValueError, "install.sh"):
            store.check(self.tmp, self.hub)

    def test_dependency_mismatch(self):
        mk = self.hub / store.APP / store.UI / "Makefile"
        mk.write_text(mk.read_text().replace("=$(PKG_VERSION)", ">=$(PKG_VERSION)"))
        with self.assertRaisesRegex(ValueError, "EXTRA_DEPENDS"):
            store.versions(self.hub / store.APP)

    def test_exclude_unpublished(self):
        for flag in ("isDraft", "isPrerelease"):
            with patch.object(store, "run", return_value=json.dumps({**self.release, flag: True})):
                with self.assertRaisesRegex(ValueError, "stable releases"):
                    store.prepare(self.args, self.tmp, self.hub)
        self.assertFalse(self.args.output.exists())

    def test_prepare(self):
        run = store.run

        def init(path):
            run("git", "init", "-q", cwd=path)
            run("git", "add", ".", cwd=path)
            run("git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                "commit", "-qm", "fixture", cwd=path)

        def fixture(repo, ref, src):
            src.mkdir()
            for directory in ("tools", "openwrt", "src", "root", "po"):
                shutil.copytree(store.ROOT / directory, src / directory, symlinks=True,
                                ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
            shutil.copy(store.ROOT / "LICENSE", src)
            for name in ("install.sh", "install-v4.sh"):
                (src / name).write_text((store.ROOT / name).read_text().replace(
                    store.label(self.current)[1:], ref[1:]))
            mk = src / "openwrt/version.mk"
            mk.write_text(f"PKG_VERSION:=99.0.0\nPKG_RELEASE:={self.current[2]+1}\n")
            init(src)
            run("git", "tag", ref, cwd=src)

        def fake_run(*cmd, **kwargs):
            return json.dumps(self.release) if cmd[0] == "gh" else run(*cmd, **kwargs)

        init(self.hub)
        with patch.object(store, "clone", fixture), patch.object(store, "run", fake_run):
            store.prepare(self.args, self.tmp, self.hub)
        repo = self.args.output / "hub"
        self.assertEqual(store.versions(repo / store.APP), ("99.0.0", self.current[2]+1, self.current[2]+1))
        self.assertIn("模拟测试", (self.args.output / "PR.md").read_text())
        self.assertEqual(run("git", "branch", "--show-current", cwd=repo),
                         "update/ikev2-manager-" + self.args.tag)
        paths = run("git", "diff", "--cached", "--name-only", cwd=repo).splitlines()
        self.assertTrue(paths and all(p.startswith(str(store.APP) + "/") for p in paths))


if __name__ == "__main__":
    unittest.main()
