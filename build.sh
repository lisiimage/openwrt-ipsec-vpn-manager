#!/bin/sh
set -eu
cd "$(dirname "$0")"
version=4.0.0_pre4-r3
[ "$#" = 0 ] || { echo "Version is pinned to the matching core" >&2; exit 1; }
mkdir -p dist
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R root/. "$stage/"
# The Python reference implementation is for development tests only.
rm -f "$stage/usr/sbin/ike-pki" "$stage/usr/libexec/ike-manager/bridge.uc"
find "$stage" -name __pycache__ -type d -prune -exec rm -rf {} +
find "$stage" -type f \( -name '*.py' -o -name '*.pyc' -o -name '.DS_Store' \) -delete
for name in ike-archive ike-crypto ppp-disconnect; do
    [ ! -e "$stage/usr/libexec/ike-manager/$name" ] || exit 1
done
if grep -rE 'python3|/usr/sbin/ike-pki' "$stage"; then exit 1; fi
chown -R 0:0 "$stage"
chmod 755 "$stage"
"${APK:-apk}" mkpkg -I name:luci-app-ikev2-manager -I version:"$version" -I arch:noarch \
 -I 'description:OpenWrt IPsec VPN Manager' -I license:MIT \
 -I "depends:ikev2-manager-core=$version firewall4 luci-base rpcd ucode ucode-mod-fs jsonfilter strongswan-swanctl xl2tpd ppp-mod-pppol2tp kmod-nft-xfrm kmod-crypto-cbc kmod-crypto-sha256 kmod-crypto-authenc kmod-crypto-sha1 kmod-crypto-hmac strongswan-mod-xauth-generic strongswan-mod-attr strongswan-mod-sha1 strongswan-mod-md5 kmod-ipsec4 kmod-crypto-gcm strongswan-charon strongswan-mod-hmac strongswan-mod-kdf strongswan-mod-sha2 strongswan-mod-constraints strongswan-mod-gcm strongswan-mod-aes strongswan-mod-random strongswan-mod-pkcs1 strongswan-mod-kernel-netlink strongswan-mod-socket-default strongswan-mod-x509 strongswan-mod-pem strongswan-mod-openssl strongswan-mod-pkcs8 strongswan-mod-revocation" \
 -F "$stage" -o "dist/luci-app-ikev2-manager-$version.apk"
