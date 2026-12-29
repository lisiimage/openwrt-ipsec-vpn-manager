"""Exercise release selection and integrity checks with local archives and mock apk."""
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

assets = Path(sys.argv[1]).resolve()
app_version = re.search(r"^version=(.+)$", Path("install-v4.sh").read_text(), re.M)[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    release = work / "openwrt_release"
    for name, body in {
        "id": "echo 0",
        "uname": 'echo "$MACHINE"',
        "wget": '[ "$3" = "https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v$VERSION/$EXPECTED" ] && cp "$ASSETS/$EXPECTED" "$2"',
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
    board_file = work / "board_name"
    source = source.replace("/tmp/sysinfo/board_name", str(board_file))
    source = source.replace('sh install-v4.sh "', '''sed -e 's|/etc/|./unused/etc/|g' -e 's|/usr/libexec/|./unused/libexec/|g' -e '/^# The package hooks/,$d' install-v4.sh > mock.sh
cp "$MOCK_RELEASE" ./openwrt_release
sed 's|./unused/etc/openwrt_release|./openwrt_release|' mock.sh > local.sh
sh local.sh "''')
    def check(system, version, expected, legacy="no", corrupt=False,
              target="x86/64", arch="x86_64", machine="x86_64", board=""):
        board_file.write_text(board + "\n")
        release.write_text(f"DISTRIB_ID={system}\nDISTRIB_RELEASE={version}\nDISTRIB_TARGET={target}\nDISTRIB_ARCH={arch}\n")
        script = source
        if corrupt:
            script = script.replace('[ "$(sha256sum bundle', 'echo x >>bundle.tar.gz\n[ "$(sha256sum bundle')
        result = subprocess.run(["/bin/sh", "-ec", script], cwd=work, text=True,
            env=dict(PATH=f"{work}:/usr/bin:/bin:/sbin:/usr/sbin", ASSETS=str(assets), VERSION=app_version,
                     MOCK_RELEASE=str(release), LEGACY=legacy, MACHINE=machine,
                     EXPECTED=f"ikev2-manager-{app_version}-{arch}.tar.gz"),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        assert expected in result.stdout, result.stdout
        assert (result.returncode == 0) == (expected == "added"), result.stdout
        if expected != "added":
            assert "update" not in result.stdout and "added" not in result.stdout
        print(system, version, target, arch, expected, "OK")
    check("OpenWrt", "25.12.7", "added")
    check("ImmortalWrt", "25.12.2", "added")
    check("OpenWrt", "24.10.0", "Supported firmware")
    check("OpenWrt", "25.12.7", "Legacy installation", legacy="yes")
    check("OpenWrt", "25.12.7", "Archive checksum mismatch", corrupt=True)

    for target, arch, machine in [
        ("armsr/armv8", "aarch64_generic", "aarch64"),
        ("armsr/armv7", "arm_cortex-a15_neon-vfpv4", "armv7l"),
        ("malta/le", "mipsel_24kc", "mips"),
    ]:
        check("OpenWrt", "25.12.7", "added", target=target, arch=arch, machine=machine)
        check("OpenWrt", "25.12.7", "Supported firmware", target=target, arch="wrong", machine=machine)
        check("ImmortalWrt", "25.12.2", "added", target=target, arch=arch, machine=machine)
        check("ImmortalWrt", "25.12.2", "Supported firmware", target=target, arch=arch, machine="wrong")
    check("OpenWrt", "25.12.7", "Supported firmware", target="rockchip/armv8",
          arch="aarch64_generic", machine="aarch64")

    pi = dict(target="bcm27xx/bcm2711", arch="aarch64_cortex-a72", machine="aarch64",
              board="raspberrypi,4-model-b")
    check("OpenWrt", "25.12.7", "added", **pi)
    check("OpenWrt", "25.12.7", "Archive checksum mismatch", corrupt=True, **pi)
    check("ImmortalWrt", "25.12.2", "Supported firmware", **pi)
    for mismatch in [dict(board=""), dict(board="raspberrypi,400"),
                     dict(arch="aarch64_generic"), dict(machine="armv7l")]:
        check("OpenWrt", "25.12.7", "Supported firmware", **{**pi, **mismatch})
    for model in ("r2s", "r4s", "r5s"):
        nano = dict(target="rockchip/armv8", arch="aarch64_generic", machine="aarch64",
                    board="friendlyarm,nanopi-" + model)
        check("OpenWrt", "25.12.7", "added", **nano)
        check("ImmortalWrt", "25.12.2", "added", **nano)
        check("OpenWrt", "25.12.7", "Supported firmware", **dict(nano, arch="aarch64_cortex-a72"))
