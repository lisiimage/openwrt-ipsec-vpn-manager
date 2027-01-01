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
    platforms = [
        ("x86/64", "x86_64", "x86_64"),
        ("armsr/armv8", "aarch64_generic", "aarch64"),
        ("rockchip/armv8", "aarch64_generic", "aarch64"),
        ("bcm27xx/bcm2711", "aarch64_cortex-a72", "aarch64"),
        ("armsr/armv7", "arm_cortex-a15_neon-vfpv4", "armv7l"),
        ("malta/le", "mipsel_24kc", "mips"),
    ]
    for system, last in (("OpenWrt", 7), ("ImmortalWrt", 2)):
        for target, arch, machine in platforms:
            args = dict(target=target, arch=arch, machine=machine)
            for patch in range(last + 1):
                check(system, f"25.12.{patch}", "added", **args)
            check(system, "25.12.0", "added", target="other/device", arch=arch,
                  machine=machine, board="other,model")
            for mismatch in (dict(arch="wrong"), dict(machine="wrong")):
                check(system, "25.12.0", "Unsupported package ABI", **{**args, **mismatch})
            check(system, f"25.12.{last + 1}", "Supported firmware", **args)
        for version in ("25.12.10", "25.12.0-rc1", "25.12", "25.12.00"):
            check(system, version, "Supported firmware")
    check("OpenWrt", "24.10.0", "Supported firmware")
    check("OpenWrt", "25.12.7", "Legacy installation", legacy="yes")
    check("OpenWrt", "25.12.7", "Archive checksum mismatch", corrupt=True)
    check("ImmortalWrt", "25.12.0", "Archive checksum mismatch", corrupt=True,
          target="bcm27xx/bcm2711", arch="aarch64_cortex-a72", machine="aarch64",
          board="raspberrypi,400")
