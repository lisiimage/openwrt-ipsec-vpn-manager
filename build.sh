#!/bin/sh
# SPDX-License-Identifier: MIT
# Build both packages with a dedicated, configured OpenWrt SDK.
set -eu
cd "$(dirname "$0")"
[ "$#" = 0 ] || { echo "Usage: SDK=/absolute/sdk sh build.sh" >&2; exit 2; }
if [ -z "${SDK:-}" ] && [ -n "${APK:-}" ]; then
    SDK=${APK%/staging_dir/host/bin/apk}
fi
: "${SDK:?Set SDK to a prepared OpenWrt SDK}"
sdk=$(cd "$SDK" && pwd)
[ -f "$sdk/include/package.mk" ] && [ -f "$sdk/.config" ] ||
    { echo 'Prepare SDK feeds and run make defconfig first' >&2; exit 1; }
grep -qx 'CONFIG_USE_APK=y' "$sdk/.config" ||
    { echo 'This build helper targets apk SDKs' >&2; exit 1; }
python3 tools/istore.py check
dest="$sdk/package/ike-manager-local"
if [ -e "$dest" ]; then
    echo "Use a fresh SDK package directory; already present: $dest" >&2
    exit 1
fi
sh tools/export-feed.sh "$dest"
trap 'rm -rf "$dest"' EXIT
src=$PWD
pkg_version=$(sed -n 's/^PKG_VERSION:=//p' openwrt/version.mk)
mkdir -p "${OUT_DIR:-dist/$pkg_version}"
out=$(cd "${OUT_DIR:-dist/$pkg_version}" && pwd)
version=$pkg_version-r$(sed -n 's/^PKG_RELEASE:=//p' openwrt/version.mk)
cd "$sdk"
for pkg in ikev2-manager-core luci-app-ikev2-manager; do
    sed -i "/^CONFIG_PACKAGE_$pkg=/d; /^# CONFIG_PACKAGE_$pkg is not set$/d" .config
    echo "CONFIG_PACKAGE_$pkg=m" >>.config
done
make defconfig
for pkg in ikev2-manager-core luci-app-ikev2-manager; do
    grep -Eq "^CONFIG_PACKAGE_$pkg=(m|y)$" .config || { echo "$pkg not selectable" >&2; exit 1; }
    # Build the translation compiler before skipping target runtime dependencies.
    if [ "$pkg" = luci-app-ikev2-manager ]; then
        make -j"${JOBS:-2}" package/feeds/luci/luci-base/host/compile V=s
        set -- NO_DEPS=1
    else
        set --
    fi
    make "$@" -j"${JOBS:-2}" "package/ike-manager-local/$pkg/compile" V=s
    name="$pkg-$version.apk"
    file=$(find bin/packages -name "$name" -type f -print)
    [ -f "$file" ] || { echo "Expected one $name" >&2; exit 1; }
    cp "$file" "$out/"
done
cd "$out"
cp "$src/install-v4.sh" .
sha256sum "ikev2-manager-core-$version.apk" "luci-app-ikev2-manager-$version.apk" install-v4.sh >SHA256SUMS
