#!/bin/sh
# Disposable OpenWrt test guest only. Never target the running system.
set -eu
cd "$(dirname "$0")/.."
umask 077
base=$(mktemp -d /tmp/ike-package.XXXXXX)
trap 'rm -rf "$base"' EXIT
root=$base/root
mkdir -p "$root/lib/apk" "$root/etc"
cp -R /lib/apk/db "$root/lib/apk/"
cp -R /etc/apk "$root/etc/"
rm -rf "$root/etc/apk/repositories.d"
touch "$root/etc/apk/repositories"
pkg=luci-app-ikev2-manager
core=ikev2-manager-core
version=4.0.0-r1
out=${OUT_DIR:-$PWD/dist/4.0.0}
apktest() {
    if [ "$1" = info ]; then apk --root "$root" --no-network "$@"; return; fi
    apk --root "$root" --no-network --no-scripts --force-non-repository --allow-untrusted "$@"
}
install_pair() {
    apktest add "$out/$pkg-$version.apk" "$out/$core-$version.apk" >"$base/installed"
    apktest info -v | grep -Fx "$pkg-$version"
    apktest info -v | grep -Fx "$core-$version"
    if grep -rE 'python3|/usr/sbin/ike-pki' "$root/usr/libexec"; then exit 1; fi
    for rpc in ike.setup ike.manager ike.compat; do
        "$root/usr/libexec/rpcd/$rpc" list >/dev/null
    done
    test -x "$root/usr/libexec/ike-manager/ike-crypto"
    test ! -e "$root/usr/sbin/ike-pki"
}
apktest info -v | grep "^$pkg-3[.]"
mkdir -p "$root/etc/ike-manager"
echo synthetic >"$root/etc/ike-manager/state.json"
install_pair
TEST_PACKAGE_ROOT="$root" TEST_NATIVE_ARCHIVE=1 TEST_NATIVE_PKI=1 python3 tests/restore_lab.py
# No repository index in this offline fixture. Retain the actual installed
# dependencies in the copied world so a second install can resolve them.
apktest info -R "$pkg" "$core" | grep -E "^[a-z0-9][a-z0-9+_.-]*$" >>"$root/etc/apk/world"

apktest del "$pkg" "$core" >"$base/removed"
test ! -f "$root/usr/libexec/rpcd/ike.manager"
test ! -e "$root/usr/libexec/ike-manager/ike-crypto"
grep -qx synthetic "$root/etc/ike-manager/state.json"
install_pair
grep -qx synthetic "$root/etc/ike-manager/state.json"
echo "PASS: isolated APK upgrade, removal, protected state retention and reinstall"
