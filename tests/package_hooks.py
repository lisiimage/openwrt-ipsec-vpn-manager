"""Run package hooks with private paths and simulated services. No router required."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest


class Hooks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.events = self.root / "events"
        self.events.touch()
        self.hold = self.root / "var/run/ike-manager-installing"
        self.hold.mkdir(parents=True)
        self.state = self.root / "etc/ike-manager"
        self.state.mkdir(parents=True)
        self.env = dict(PATH=str(self.root) + ":/usr/bin:/bin", LOG=str(self.events))
        src = Path("root/usr/libexec/ike-manager/package").read_text()
        for prefix in ["/etc/", "/var/", "/usr/libexec/", "/tmp/"]:
            src = src.replace(prefix, "$FAKE" + prefix)
        self.env["FAKE"] = tmp.name
        self.hook = self.root / "hook"
        self.hook.write_text(src)
        mock = self.root / "mock"
        mock.write_text("""#!/bin/sh
name=${0##*/}
echo "$name $*" >>"$LOG"
case "$name" in
  swanctl) echo xauth-generic ;;
  xl2tpd) test "$INDEPENDENT" = 1 ;;
  ubus)
    echo ike.manager; echo ike.setup
    if [ "$MISSING" = 1 ]; then echo ike.compat.extra; else echo ike.compat; fi ;;
  jsonfilter)
    case "$*" in
      *@.l2tp) echo "${L2TP:-false}" ;;
      *@.loaded) echo "${LOADED:-true}" ;;
      *@.ok) echo true ;;
    esac ;;
  ike.setup) test "$RETIRE_FAIL" != 1 ;;
esac
""")
        mock.chmod(0o755)
        for name in ("logger", "swanctl", "jsonfilter", "ubus", "sleep",
                     "etc/init.d/swanctl", "etc/init.d/xl2tpd", "etc/init.d/rpcd",
                     "etc/init.d/ike-compat", "etc/init.d/ike-pki",
                     "usr/libexec/rpcd/ike.setup", "usr/libexec/rpcd/ike.manager",
                     "usr/libexec/rpcd/ike.compat"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(mock)

    def invoke(self, op, success=True, **env):
        result = subprocess.run(["sh", self.hook, op], env={**self.env, **env},
                                text=True, capture_output=True, timeout=8)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return self.events.read_text()

    def configured(self):
        for name in ["compat.json", "state.json"]:
            (self.state / name).write_text("{}")

    def test_staged_feed(self):
        out = self.root / "feed"
        subprocess.run(["sh", "tools/export-feed.sh", out], check=True)
        core = out / "ikev2-manager-core"
        app = out / "luci-app-ikev2-manager"
        self.assertEqual((core / "version.mk").read_bytes(), (app / "version.mk").read_bytes())
        self.assertEqual({f.name for f in (core / "src").iterdir()},
                         {"archive.c", "crypto.c", "ppp-disconnect.c", "Makefile"})
        files = app / "files"
        for name in ["usr/libexec/ike-manager/package", "usr/libexec/ike-manager/ppp-up.uc",
                     "usr/libexec/rpcd/ike.setup", "usr/libexec/rpcd/ike.manager",
                     "usr/libexec/rpcd/ike.compat", "etc/init.d/ike-compat"]:
            self.assertEqual((files / name).stat().st_mode & 0o777, 0o755)
        self.assertTrue((files / "lib/upgrade/keep.d/ike-manager").is_file())
        for pattern in ("*.py*", "bridge.uc", "*.pem", "*.key", "*.p12", "state.json", "compat.json"):
            self.assertFalse(list(files.rglob(pattern)))
        hub = self.root / "hub"
        subprocess.run(["sh", "tools/export-feed.sh", hub, "istore"], check=True)
        meta = hub / "apps/ikev2-manager/app-meta-ikev2-manager/Makefile"
        self.assertIn("META_DEPENDS:=+luci-app-ikev2-manager\n", meta.read_text())
        self.assertIn("call BuildPackage", meta.read_text())
        self.assertEqual((meta.parent / "logo.png").read_bytes(),
                         Path("openwrt/istore-logo.png").read_bytes())

    def test_desktop_registration(self):
        hub = self.root / "hub"
        subprocess.run(["sh", "tools/export-feed.sh", hub, "istore"], check=True)
        app = hub / "apps/ikev2-manager/luci-app-ikev2-manager"
        entry = app / "files/usr/share/linkease/apps.d/30-ikev2-manager.json"
        manifest = app / "files" / entry.readlink().relative_to("/")
        data = json.loads(manifest.read_text())
        self.assertEqual(data["standalone"]["url"], "/cgi-bin/luci/admin/vpn/ipsec")
        self.assertEqual(app / "files" / Path(data["staticRoot"]).relative_to("/"), manifest.parent)
        legacy = self.root / "usr/share/linkeasefull/desktop-apps.d" / entry.name
        def run(name, **env):
            hook = (app / "Makefile").read_text().split("/" + name + "\n")[1].split("endef")[0]
            subprocess.run(["sh", "-c", hook.replace("$$", "$")], check=True,
                           env=dict(self.env, IPKG_INSTROOT=str(self.root), **env))
        run("postinst")
        run("postinst")
        run("prerm", PKG_UPGRADE="1")
        self.assertEqual(entry.readlink(), legacy.readlink())
        run("prerm")
        self.assertFalse(legacy.is_symlink())
        legacy.symlink_to("/missing/custom")
        run("postinst")
        run("prerm")
        self.assertEqual(legacy.readlink(), Path("/missing/custom"))

    def test_offline_and_upgrade(self):
        self.invoke("install", IPKG_INSTROOT="/image")
        self.invoke("remove", IPKG_NO_SCRIPT="1")
        self.assertEqual(self.invoke("remove", PKG_UPGRADE="1"), "")

    def test_orphan_credentials(self):
        for file in ["private/ike-manager.pem", "conf.d/ike-compat.conf"]:
            path = self.root / "etc/swanctl" / file
            path.parent.mkdir(parents=True)
            path.write_text("fixture")
            self.assertNotIn("swanctl enable", self.invoke("install", False))
            path.unlink()

    def test_reinstall_and_remove(self):
        self.configured()
        self.invoke("install")
        log = self.invoke("install", PKG_UPGRADE="1")
        self.assertEqual(log.count("ike.manager call refresh"), 2)
        self.assertEqual(log.count("ike.compat boot"), 2)
        self.assertFalse(self.hold.exists())
        log = self.invoke("remove")
        self.assertIn("ike.setup retire", log)
        for svc in ("swanctl", "xl2tpd"):
            self.assertNotIn(svc + " stop", log)
        for name in ["compat.json", "state.json"]:
            self.assertEqual((self.state / name).read_text(), "{}")

    def test_conflict_and_crl(self):
        self.configured()
        self.invoke("install", False, LOADED="false")
        log = self.invoke("install", False, INDEPENDENT="1", L2TP="true")
        self.assertNotIn("xl2tpd stop", log)
        self.assertNotIn("ike.compat boot", log)
        self.assertTrue(self.hold.exists())

    def test_rpc_requires_exact_names(self):
        self.assertEqual(self.invoke("install", False, MISSING="1").count("sleep 1"), 30)

    def test_failed_retirement(self):
        log = self.invoke("remove", False, RETIRE_FAIL="1")
        self.assertIn("ike-pki start", log)


if __name__ == "__main__":
    unittest.main()
