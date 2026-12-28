#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
umask 077
fail() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ -f /etc/openwrt_release ] && command -v apk >/dev/null || fail 'Requires root on an apk-based OpenWrt system'
if [ "$#" = 1 ] && [ "$1" = remove ]; then
    apk info -e ikev2-manager-core >/dev/null && [ -x /usr/libexec/ike-manager/package ] || fail 'No v4 installation detected'
    apk del luci-app-ikev2-manager ikev2-manager-core
    echo 'Protected state retained in /etc/ike-manager.'
    exit 0
fi
[ "$#" = 0 ] || fail 'Usage: sh install.sh [remove]'
. /etc/openwrt_release
case "${DISTRIB_ID:-}-${DISTRIB_RELEASE:-}" in
    OpenWrt-25.12.7|ImmortalWrt-25.12.2) ;;
    *) fail 'Supported firmware: OpenWrt 25.12.7 or ImmortalWrt 25.12.2' ;;
esac
machine=$(uname -m)
platform="${DISTRIB_TARGET:-}:${DISTRIB_ARCH:-}:$machine"
unsupported() {
    fail "Supported firmware/target/ABI mismatch: $DISTRIB_ID $DISTRIB_RELEASE $platform ${board:-}. Run: cat /etc/openwrt_release"
}
case "$platform" in
    rockchip/armv8:aarch64_generic:aarch64)
        board=$(cat /tmp/sysinfo/board_name 2>/dev/null || true)
        case "$board" in
            friendlyarm,nanopi-r2s|friendlyarm,nanopi-r4s|friendlyarm,nanopi-r5s) ;;
            *) unsupported ;;
        esac
        ;;
    bcm27xx/bcm2711:aarch64_cortex-a72:aarch64)
        board=$(cat /tmp/sysinfo/board_name 2>/dev/null || true)
        [ "$DISTRIB_ID" = OpenWrt ] && [ "$board" = raspberrypi,4-model-b ] || unsupported
        ;;
esac
case "$platform" in
    bcm27xx/bcm2711:aarch64_cortex-a72:aarch64) target=aarch64_cortex-a72; digest=47c85c1cf5bc8f4e423f4dcaa6741134e10ffe4cb12c6c49a0020030b7b8bddf ;;
    rockchip/armv8:aarch64_generic:aarch64|armsr/armv8:aarch64_generic:aarch64) target=aarch64_generic; digest=e33c832a0967ca97336f7dfb32f0be74a536a3491b2f313306a191bea62178eb ;;
    armsr/armv7:arm_cortex-a15_neon-vfpv4:armv7l) target=arm_cortex-a15_neon-vfpv4; digest=1c83fb555b1ed78a1087d2627c87e72dcbb4b4f0c7efa9ba12dae892d81de4f3 ;;
    malta/le:mipsel_24kc:mips) target=mipsel_24kc; digest=1b2b9af94f624e23f51d999279ffb797614d12f18905bc1fc1c7f19dc45c41c9 ;;
    x86/64:x86_64:x86_64) target=x86_64; digest=f392a2a1b04bcc14303dd8b3da0e18e8eaed2529a95ef9bad9e4d82b67416be4 ;;
    *) unsupported ;;
esac
version=4.0.0-r2
release=v4.0.0-r2.1
work=$(mktemp -d /tmp/ike-install.XXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
wget -O bundle.tar.gz "https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/$release/ikev2-manager-$version-$target.tar.gz"
[ "$(sha256sum bundle.tar.gz | cut -d' ' -f1)" = "$digest" ] || fail 'Archive checksum mismatch'
tar -xzf bundle.tar.gz
sha256sum -c SHA256SUMS
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)"
