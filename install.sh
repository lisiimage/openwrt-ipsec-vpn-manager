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
    bcm27xx/bcm2711:aarch64_cortex-a72:aarch64) target=aarch64_cortex-a72; digest=e63a857d43898bb1e73405d5d2c36d5ef7763966f2aebf873654f673ba7a6dff ;;
    rockchip/armv8:aarch64_generic:aarch64|armsr/armv8:aarch64_generic:aarch64) target=aarch64_generic; digest=c1f88895e25e0c25816f24f5eb386437baeaf6323afb103787566ed6b5d16cc8 ;;
    armsr/armv7:arm_cortex-a15_neon-vfpv4:armv7l) target=arm_cortex-a15_neon-vfpv4; digest=abe7a45a8b33d11c44013ffb196a72c88330bfff98cc9e24b33e77aa4cd696ca ;;
    malta/le:mipsel_24kc:mips) target=mipsel_24kc; digest=62c2bda2a5a2f727ec19e916e1f050659aaa42b14de3d72a8b781681a1694a67 ;;
    x86/64:x86_64:x86_64) target=x86_64; digest=6e806ba8d5bc13266c286d8fc08c618cae4ee304ad13c5a80b3d3f4f4738635c ;;
    *) unsupported ;;
esac
version=4.0.0-r3
release=v4.0.0-r3
work=$(mktemp -d /tmp/ike-install.XXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
wget -O bundle.tar.gz "https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/$release/ikev2-manager-$version-$target.tar.gz"
[ "$(sha256sum bundle.tar.gz | cut -d' ' -f1)" = "$digest" ] || fail 'Archive checksum mismatch'
tar -xzf bundle.tar.gz
sha256sum -c SHA256SUMS
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)"
