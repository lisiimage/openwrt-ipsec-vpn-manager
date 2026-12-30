#!/bin/sh
# SPDX-License-Identifier: MIT
# Produce standalone source package directories. Never copy a whole checkout.
set -eu
umask 022
case "$#:${2:-}" in
    1:|2:istore) ;;
    *) echo "Usage: $0 NEW_DIRECTORY [istore]" >&2; exit 2 ;;
esac
mkdir "$1"
out=$(cd "$1" && pwd)
cd "$(dirname "$0")/.."
if [ "${2:-}" = istore ]; then
    out="$out/apps/ikev2-manager"
    meta="$out/app-meta-ikev2-manager"
    mkdir -p "$meta"
    release=$(sed -n 's/^PKG_RELEASE:=//p' openwrt/version.mk)
    # Preserve the already shipped App Hub revision for this tag only.
    if grep -Fxq 'PKG_VERSION:=4.0.0' openwrt/version.mk && [ "$release" = 3 ]; then
        release=4
    fi
    case "$release" in ''|0*|*[!0-9]*) echo 'Invalid PKG_RELEASE' >&2; exit 1;; esac
    # App Hub expects a literal release in the exported meta Makefile.
    sed 's/$(ISTORE_RELEASE)/'"$release"'/g' openwrt/istore.mk >"$meta/Makefile"
    grep -Fxq "PKG_RELEASE:=$release" "$meta/Makefile"
    cp openwrt/version.mk "$meta/version.mk"
    cp LICENSE "$meta/"
    install -m 644 openwrt/istore-logo.png "$meta/logo.png"
fi
core="$out/ikev2-manager-core"
app="$out/luci-app-ikev2-manager"
mkdir -p "$core/src" "$app/files"
for d in "$core" "$app"; do
    cp LICENSE "$d/"
    cp openwrt/version.mk "$d/version.mk"
done
cp openwrt/Makefile "$core/"
cp src/Makefile src/archive.c src/crypto.c src/ppp-disconnect.c "$core/src/"
cp openwrt/luci.mk "$app/Makefile"

stage() {
    mode=$1
    dir=$2
    shift 2
    mkdir -p "$app/files/$dir"
    for name do
        file="$dir/$name"
        test ! -L "root/$file"
        install -m "$mode" "root/$file" "$app/files/$file"
    done
}
stage 755 etc/init.d ike-compat ike-lns ike-pki
stage 644 etc/hotplug.d/iface 95-ike-compat
stage 644 lib/upgrade/keep.d ike-manager
stage 755 usr/libexec/rpcd ike.setup ike.manager ike.compat
stage 755 usr/libexec/ike-manager compat-boot maintain package ppp-up.uc sessions
stage 644 usr/libexec/ike-manager compat.uc config.uc firewall.uc identity.uc lns.uc \
    network.uc parse-sa.uc pki.uc ppp.uc reload.uc runtime.uc sa.uc swanctl.uc \
    transfers.uc validate.uc
stage 644 usr/share/luci/menu.d ike-manager.json
stage 644 usr/share/rpcd/acl.d ike-manager.json
stage 644 www/luci-static/resources ike-errors.js
mkdir -p "$app/po/zh_Hans"
install -m 644 po/zh_Hans/ikev2-manager.po "$app/po/zh_Hans/"
stage 644 www/luci-static/resources/view ike-compat.js ike-manager.js ike-setup.js ike-tabs.js

if [ "${2:-}" = istore ]; then
    share="$app/files/usr/share"
    mkdir -p "$share/ikev2-manager" "$share/linkease/apps.d"
    cp openwrt/ikev2-manager-plugin.json "$share/ikev2-manager/"
    ln -s /usr/share/ikev2-manager/ikev2-manager-plugin.json "$share/linkease/apps.d/30-ikev2-manager.json"
    awk -f openwrt/istore-hooks.awk openwrt/luci.mk >"$app/Makefile"
fi
