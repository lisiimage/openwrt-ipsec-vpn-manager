"""Exercise release selection and integrity checks with local archives and mock apk."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

assets = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    release = work / "openwrt_release"
    for name, body in {
        "id": "echo 0",
        "uname": "echo x86_64",
        "wget": 'cp "$ASSETS/${3##*/}" "$2"',
        "apk": '''case "$1" in
          info) [ "$3" = luci-app-ikev2-manager ] && [ "$LEGACY" = yes ] ;;
          update) echo update ;;
          add) test -f "$3" && test -f "$4" && echo added ;;
          *) exit 2 ;;
        esac''',
    }.items():
        script = work / name
        script.write_text("#!/bin/sh\n" + body + "\n")
        script.chmod(0o755)
    # No host root paths or actual package operations.
    source = (assets / "install.sh").read_text().replace("/etc/openwrt_release", str(release))
    source = source.replace('sh install-v4.sh "', '''sed -e 's|/etc/|./unused/etc/|g' -e 's|/usr/libexec/|./unused/libexec/|g' -e '/^# The package hooks/,$d' install-v4.sh > mock.sh
cp "$MOCK_RELEASE" ./openwrt_release
sed 's|./unused/etc/openwrt_release|./openwrt_release|' mock.sh > local.sh
sh local.sh "''')
    def check(system, version, expected, legacy="no", corrupt=False):
        release.write_text(f"DISTRIB_ID={system}\nDISTRIB_RELEASE={version}\nDISTRIB_TARGET=x86/64\n")
        script = source
        if corrupt:
            script = script.replace('[ "$(sha256sum bundle', 'echo x >>bundle.tar.gz\n[ "$(sha256sum bundle')
        result = subprocess.run(["/bin/sh", "-ec", script], cwd=work, text=True,
            env=dict(PATH=f"{work}:/usr/bin:/bin:/sbin:/usr/sbin", ASSETS=str(assets),
                     MOCK_RELEASE=str(release), LEGACY=legacy),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        assert expected in result.stdout, result.stdout
        assert (result.returncode == 0) == (expected == "added"), result.stdout
        if expected != "added":
            assert "update" not in result.stdout and "added" not in result.stdout
        print(system, version, expected, "OK")
    check("OpenWrt", "25.12.7", "added")
    check("ImmortalWrt", "25.12.2", "added")
    check("OpenWrt", "24.10.0", "Supported firmware")
    check("OpenWrt", "25.12.7", "Legacy installation", legacy="yes")
    check("OpenWrt", "25.12.7", "Archive checksum mismatch", corrupt=True)
