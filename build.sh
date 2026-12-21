#!/bin/sh
set -eu
cd "$(dirname "$0")"
version=${1:-3.2.1-r1}
case "$version" in *[!0-9.r-]*) exit 1;; esac
mkdir -p dist
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R root/. "$stage/"
chown -R 0:0 "$stage"
chmod 755 "$stage"
"${APK:-apk}" mkpkg -I name:luci-app-ikev2-manager -I version:"$version" -I arch:noarch \
 -I 'description:OpenWrt IPsec VPN Manager' -I license:MIT \
 -I 'depends:firewall4 luci-base rpcd ucode openssl-util python3 python3-cryptography strongswan-swanctl xl2tpd ppp-mod-pppol2tp kmod-nft-xfrm kmod-crypto-cbc kmod-crypto-sha256 kmod-crypto-authenc kmod-crypto-sha1 kmod-crypto-hmac strongswan-mod-xauth-generic strongswan-mod-attr strongswan-mod-sha1 strongswan-mod-md5 kmod-ipsec4 kmod-crypto-gcm strongswan-charon strongswan-mod-hmac strongswan-mod-kdf strongswan-mod-sha2 strongswan-mod-constraints strongswan-mod-gcm strongswan-mod-aes strongswan-mod-random strongswan-mod-pkcs1 strongswan-mod-kernel-netlink strongswan-mod-socket-default strongswan-mod-x509 strongswan-mod-pem strongswan-mod-openssl strongswan-mod-pkcs8 strongswan-mod-revocation' \
 -F "$stage" -o "dist/luci-app-ikev2-manager-$version.apk"
