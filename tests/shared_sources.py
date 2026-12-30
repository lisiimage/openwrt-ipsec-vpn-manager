"""Check the exported content and metadata, including Weblate boundaries."""
import gettext
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import immortal
from istore import ROOT, CORE, UI, APP


class Shared(unittest.TestCase):
    def test_catalog(self):
        po = ROOT / 'po/zh_Hans/ikev2-manager.po'
        pot = ROOT / 'po/templates/ikev2-manager.pot'
        subprocess.run(['msgcmp', po, pot], check=True)
        mo = subprocess.check_output(['msgfmt', '--check', '-o', '-', po])
        count = len(gettext.GNUTranslations(io.BytesIO(mo))._catalog) - 1
        self.assertGreater(count, 0)
        print(count, 'translated messages')

    def test_shared_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src = base / 'source'
            for folder in ('openwrt', 'root', 'src', 'po', 'tools'):
                shutil.copytree(ROOT / folder, src / folder, symlinks=True)
            shutil.copy(ROOT / 'LICENSE', src)
            mk = src / 'openwrt/version.mk'
            mk.write_text('PKG_VERSION:=88.0.2\nPKG_RELEASE:=7\n')
            self.assertFalse(list((src / 'openwrt/immortalwrt').rglob('*.js')))
            archive = base / 'test.tar.gz'
            with tarfile.open(archive, 'w:gz') as tar:
                tar.add(src / 'src', 'openwrt-ipsec-vpn-manager-88.0.2-r7/src')
            out = base / 'review'
            from unittest.mock import patch
            with patch.object(immortal, 'ROOT', src):
                immortal.render(out, 'v88.0.2-r7', archive)
            ui = out / 'luci/applications' / UI
            core = out / 'packages/net' / CORE
            for package in (ui, core):
                recipe = (package / 'Makefile').read_text()
                self.assertIn('PKG_VERSION:=88.0.2\nPKG_RELEASE:=7', recipe)
                self.assertNotIn('@VERSION@', recipe)
            self.assertFalse(list(ui.rglob('*.po')))
            self.assertTrue((ui / 'po/templates/ikev2-manager.pot').is_file())
            subprocess.run(['sh', 'tools/export-feed.sh', base / 'hub', 'istore'], cwd=src, check=True)
            hub = base / 'hub' / APP
            for file in (ui / 'root').rglob('*'):
                if file.is_file():
                    path = file.relative_to(ui / 'root')
                    self.assertEqual(file.read_bytes(), (src / 'root' / path).read_bytes())
            for file in (src / 'root/www').rglob('*.js'):
                path = file.relative_to(src / 'root/www')
                self.assertEqual(file.read_bytes(), (ui / 'htdocs' / path).read_bytes())
                self.assertEqual(file.read_bytes(), (hub / UI / 'files/www' / path).read_bytes())
            self.assertEqual((hub / UI / 'po/zh_Hans/ikev2-manager.po').read_bytes(),
                             (src / 'po/zh_Hans/ikev2-manager.po').read_bytes())
            for file in (hub / CORE / 'src').iterdir():
                self.assertEqual(file.read_bytes(), (src / 'src' / file.name).read_bytes())


if __name__ == '__main__':
    unittest.main()
