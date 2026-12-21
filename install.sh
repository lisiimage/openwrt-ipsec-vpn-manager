#!/bin/sh
# OpenWrt 25.12 / apk. Usage: sh install.sh [local.apk sha256] or sh install.sh remove
set -eu
umask 077
pkg=luci-app-ikev2-manager
version=3.3.0-r3
expected=858880778a665b9c4e21058a9661ad6db4c1aaf484f4caeb90689ebb64afc559
base=https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v$version
fail() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ -f /etc/openwrt_release ] && command -v apk >/dev/null || fail "Requires OpenWrt with apk, as root"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if [ "${1:-}" = remove ]; then
    [ -x /usr/libexec/rpcd/ike.setup ] || fail "Manager is not installed"
    /etc/init.d/ike-pki stop 2>/dev/null || true
    /etc/init.d/ike-compat stop 2>/dev/null || true
    /usr/libexec/rpcd/ike.setup retire || { /etc/init.d/ike-pki start; exit 1; }
    /etc/init.d/ike-pki disable
    /etc/init.d/ike-compat disable
    apk del "$pkg"
    rm -f /tmp/luci-indexcache*
    /etc/init.d/rpcd restart
    echo "Removed. Protected state retained in /etc/ike-manager."
    exit 0
fi
echo "IPsec VPN Manager $version"
if [ -s /etc/ike-manager/compat.json ]; then
    echo "Upgrade / 升级期间 L2TP 可能断开。L2TP clients may need to reconnect."
fi
if [ "$#" = 0 ]; then
    wget -O "$tmp/$pkg.apk" "$base/$pkg-$version.apk"
elif [ "$#" = 2 ]; then
    cp "$1" "$tmp/$pkg.apk"
    expected=$2
else
    fail "Usage: sh install.sh [local.apk sha256 | remove]"
fi
[ "$(sha256sum "$tmp/$pkg.apk" | cut -d' ' -f1)" = "$expected" ] || fail "SHA-256 mismatch"
[ "$(df -Pk / | awk 'END {print $4}')" -gt 65536 ] || fail "Requires 64 MiB free space"
new_lns=0
command -v xl2tpd >/dev/null || new_lns=1
echo "Installing dependencies / 正在安装依赖，请勿关闭终端"
apk update
apk add --allow-untrusted "$tmp/$pkg.apk"
if [ "$new_lns" = 1 ]; then
    /etc/init.d/xl2tpd stop
    /etc/init.d/xl2tpd disable
fi
for path in /usr/libexec/ike-manager /usr/libexec/rpcd; do
    [ -d "$path" ] && [ ! -L "$path" ] && chown root:root "$path"
done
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
    echo '{"op":"refresh"}' | /usr/sbin/ike-pki
fi
if [ -s /etc/ike-manager/compat.json ]; then
    /usr/libexec/rpcd/ike.compat boot | grep -q '"ok": true' || fail 'Check network bindings and swanctl'
fi
if /etc/init.d/ike-pki running; then /etc/init.d/ike-pki restart; else /etc/init.d/ike-pki start; fi
rm -f /tmp/luci-indexcache*
/etc/init.d/rpcd restart
sleep 2
for object in ike.setup ike.manager ike.compat; do
    ubus list "$object" | grep -Fxq "$object" || fail "rpcd not ready: $object"
done
[ -x /usr/libexec/ike-manager/sessions ] && [ -s /www/luci-static/resources/view/ike-tabs.js ] || fail 'Incomplete installation'
echo 'Ready. HTTPS LuCI → VPN → IPsec VPN 管理 → 初始化向导 (Setup)'
echo 'Refresh or sign in again. HTTP is view-only. / 请刷新或重新登录，HTTP 仅可查看。'
