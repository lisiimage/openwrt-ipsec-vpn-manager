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
[ "${DISTRIB_TARGET:-}" = x86/64 ] && [ "$(uname -m)" = x86_64 ] || fail 'Requires x86/64'
case "${DISTRIB_ID:-}-${DISTRIB_RELEASE:-}" in
    OpenWrt-25.12.7) target=openwrt-25.12.7-x86_64; digest=6a24859fab1d5b260489b6087d37dbb8150ff2621a32a65690057dabd64c6d81 ;;
    ImmortalWrt-25.12.2) target=immortalwrt-25.12.2-x86_64; digest=b4c65097d26724f1f0840114a84cf95bca0513b8ebf71fe07cdeb4444754158a ;;
    *) fail 'Supported firmware: OpenWrt 25.12.7 or ImmortalWrt 25.12.2' ;;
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
