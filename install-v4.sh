#!/bin/sh
# Local pre-release pair only. Keep install.sh pinned to the stable release.
set -eu
umask 077
app=luci-app-ikev2-manager
core=ikev2-manager-core
version=4.0.0_pre4-r4
fail() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ -f /etc/openwrt_release ] && command -v apk >/dev/null || fail "Requires OpenWrt with apk, as root"
[ -z "${IPSEC_SITE_DIR:-}" ] || fail 'Migrate custom site rules on v3 before upgrading.'
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if [ "$#" = 1 ] && [ "$1" = remove ]; then
    apk info -e "$core" >/dev/null || fail 'v4 core missing'
    /etc/init.d/ike-pki stop
    /usr/libexec/rpcd/ike.setup retire || { /etc/init.d/ike-pki start; exit 1; }
    /etc/init.d/ike-pki disable
    /etc/init.d/ike-compat disable
    apk del "$app" "$core"
    rm -f /tmp/luci-indexcache*
    /etc/init.d/rpcd restart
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
new_lns=0
command -v xl2tpd >/dev/null || new_lns=1
apk update
apk add --allow-untrusted "$tmp/$core-$version.apk" "$tmp/$app-$version.apk"
if [ "$new_lns" = 1 ]; then
    /etc/init.d/xl2tpd stop
    /etc/init.d/xl2tpd disable
fi
/etc/init.d/swanctl enable
/etc/init.d/swanctl running || /etc/init.d/swanctl start
n=0
until swanctl --stats >"$tmp/stats" 2>/dev/null; do
    n=$((n+1))
    [ "$n" -le 15 ] || fail 'charon not ready, check logread'
    sleep 1
done
grep -q xauth-generic "$tmp/stats" || fail 'Schedule a swanctl restart to activate new plugins, then rerun'
/etc/init.d/ike-pki enable
/etc/init.d/ike-compat enable
if [ -s /etc/ike-manager/state.json ]; then
    reply=$(echo '{}' | /usr/libexec/rpcd/ike.manager call refresh)
    [ "$(echo "$reply" | jsonfilter -e '@.loaded')" = true ] || fail 'CRL publication not confirmed'
fi
if [ -s /etc/ike-manager/compat.json ]; then
    reply=$(/usr/libexec/rpcd/ike.compat boot)
    [ "$(echo "$reply" | jsonfilter -e '@.ok')" = true ] || fail 'Check network bindings and swanctl'
fi
if /etc/init.d/ike-pki running; then /etc/init.d/ike-pki restart; else /etc/init.d/ike-pki start; fi
rm -f /tmp/luci-indexcache*
/etc/init.d/rpcd restart
# Slow targets may register the exec plugins several seconds apart.
n=0
while :; do
    ubus list >"$tmp/objects" 2>/dev/null || : >"$tmp/objects"
    missing=
    for object in ike.setup ike.manager ike.compat; do
        grep -Fxq "$object" "$tmp/objects" || missing="$missing $object"
    done
    [ -n "$missing" ] || break
    [ "$n" -lt 30 ] || fail "rpcd not ready:$missing"
    sleep 1
    n=$((n+1))
done
echo "Installed $version. Use HTTPS LuCI to verify VPN settings."
