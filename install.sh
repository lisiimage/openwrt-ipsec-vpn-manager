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
    bcm27xx/bcm2711:aarch64_cortex-a72:aarch64) target=aarch64_cortex-a72; digest=96783d9b3aaa9d5bdf070de7fe1ab6195a1c0c2ba76046c95d062c1480a2bdc0 ;;
    rockchip/armv8:aarch64_generic:aarch64|armsr/armv8:aarch64_generic:aarch64) target=aarch64_generic; digest=a17bed7e09ea7e38cf85d880a2be73f98e7e360eeac4e60e4512b910237dc17d ;;
    armsr/armv7:arm_cortex-a15_neon-vfpv4:armv7l) target=arm_cortex-a15_neon-vfpv4; digest=854af8e7b17ddee6945ffc9c4184e7a07a5e782e57b0f1cce033e3b07bb4ac2b ;;
    malta/le:mipsel_24kc:mips) target=mipsel_24kc; digest=8e2732d20f74aae247d2fb0dbe45cb2b30ff33250d903ab61471ad6684ec6ad1 ;;
    x86/64:x86_64:x86_64) target=x86_64; digest=72374d58cdc6b7a05b13416cf84ff00ed1b4801dc225ecd7bf4fcf5631bc2b14 ;;
    *) unsupported ;;
esac
version=4.0.2-r7
release=v4.0.2-r7
work=$(mktemp -d /tmp/ike-install.XXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
wget -O bundle.tar.gz "https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/$release/ikev2-manager-$version-$target.tar.gz"
[ "$(sha256sum bundle.tar.gz | cut -d' ' -f1)" = "$digest" ] || fail 'Archive checksum mismatch'
tar -xzf bundle.tar.gz
sha256sum -c SHA256SUMS
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)"
