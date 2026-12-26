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
case "${DISTRIB_ID:-}-${DISTRIB_RELEASE:-}:${DISTRIB_TARGET:-}:${DISTRIB_ARCH:-}:$(uname -m)" in
    OpenWrt-25.12.7:armsr/armv8:aarch64_generic:aarch64) target=openwrt-25.12.7-aarch64_generic; digest=3ea8a0526aa76f54873eda78b038ed50f1519a4fb032c64708142652884fba1d ;;
    OpenWrt-25.12.7:armsr/armv7:arm_cortex-a15_neon-vfpv4:armv7l) target=openwrt-25.12.7-arm_cortex-a15_neon-vfpv4; digest=01682ffb5181bd4cb21ef413c22c135625b17655fe1027ed379ad5c7551608ea ;;
    OpenWrt-25.12.7:malta/le:mipsel_24kc:mips) target=openwrt-25.12.7-mipsel_24kc; digest=23d4be90581cef40ccf9259d5c26102b43aec7228d77ac7cb3841acd6d2a6c3e ;;
    OpenWrt-25.12.7:x86/64:x86_64:x86_64) target=openwrt-25.12.7-x86_64; digest=6a24859fab1d5b260489b6087d37dbb8150ff2621a32a65690057dabd64c6d81 ;;
    ImmortalWrt-25.12.2:x86/64:x86_64:x86_64) target=immortalwrt-25.12.2-x86_64; digest=b4c65097d26724f1f0840114a84cf95bca0513b8ebf71fe07cdeb4444754158a ;;
    *) fail 'Supported firmware, target and ABI must match a published build. Check /etc/openwrt_release.' ;;
esac
version=4.0.0-r1
work=$(mktemp -d /tmp/ike-install.XXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
wget -O bundle.tar.gz "https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v$version/$target-$version.tar.gz"
[ "$(sha256sum bundle.tar.gz | cut -d' ' -f1)" = "$digest" ] || fail 'Archive checksum mismatch'
tar -xzf bundle.tar.gz
sha256sum -c SHA256SUMS
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)"
