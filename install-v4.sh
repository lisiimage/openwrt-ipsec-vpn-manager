#!/bin/sh
# Install a verified local pair.
set -eu
umask 077
app=luci-app-ikev2-manager
core=ikev2-manager-core
version=4.0.2-r7
fail() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ -f /etc/openwrt_release ] && command -v apk >/dev/null || fail "Requires OpenWrt with apk, as root"
[ -z "${IPSEC_SITE_DIR:-}" ] || fail 'Migrate custom site rules on v3 before upgrading.'
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if [ "$#" = 1 ] && [ "$1" = remove ]; then
    apk info -e "$core" >/dev/null || fail 'v4 core missing'
    [ -x /usr/libexec/ike-manager/package ] || fail 'Use the installer matching the installed version'
    apk del "$app" "$core"
    echo 'Removed v4. Protected state retained in /etc/ike-manager.'
    exit 0
fi
[ "$#" = 2 ] || fail 'Usage: sh install-v4.sh CORE_SHA256 LUCI_SHA256 | remove'
cd "$(dirname "$0")"
verify() {
    file="$1-$version.apk"
    cp "$file" "$tmp/$file"
    [ "$(sha256sum "$tmp/$file" | cut -d' ' -f1)" = "$2" ] || fail "SHA-256 mismatch: $file"
}
verify "$core" "$1"
verify "$app" "$2"
if [ -x /usr/libexec/rpcd/ike.compat ]; then
    apk audit --system /usr/libexec/rpcd/ >"$tmp/audit" || fail 'Cannot check installed files'
    if grep -Eq 'rpcd/ike[.](manager|setup|compat)$' "$tmp/audit"; then
        fail 'Local changes detected. Resolve customizations before upgrading.'
    fi
fi
# Older sysupgrade archives may contain rendered credentials but no database.
if [ -s /etc/swanctl/conf.d/ike-compat.conf ] && [ ! -s /etc/ike-manager/compat.json ]; then
    fail 'Missing compat.json for existing VPN settings. Restore a complete backup first.'
fi
for kind in private x509 x509ca x509crl; do
    if [ -s "/etc/swanctl/$kind/ike-manager.pem" ] && [ ! -s /etc/ike-manager/state.json ]; then
        fail 'Missing state.json for existing VPN credentials. Restore a complete backup first.'
    fi
done
if apk info -e "$app" >/dev/null 2>&1 && ! apk info -e "$core" >/dev/null 2>&1; then
    fail 'Legacy installation detected. Direct migration to v4 is unsupported.'
fi
apk --wait 30 update || fail 'E_FEED 无法更新 APK 软件源，请检查 DNS、系统时间、网络与 APK 锁'
apk --wait 30 add --allow-untrusted "$tmp/$core-$version.apk" "$tmp/$app-$version.apk" ||
    fail 'E_APK 安装失败，请检查依赖、可写空间与 APK 锁'
# The package hooks also run for direct and store installs.
# apk may skip scripts when the same version is already installed.
/usr/libexec/ike-manager/package ready || /usr/libexec/ike-manager/package install
echo "Installed $version. Use HTTPS LuCI to verify VPN settings."
