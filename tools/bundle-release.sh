#!/bin/sh
# SPDX-License-Identifier: MIT
# Input: clean build.sh output per firmware, in subdirectories of $1.
set -eu
[ "$#" = 2 ] || { echo "Usage: $0 BUILD_ROOT NEW_OUTPUT_DIR" >&2; exit 2; }
base=$(cd "$1" && pwd)
mkdir "$2"
out=$(cd "$2" && pwd)
cd "$(dirname "$0")/.."
src=$PWD
version=$(sed -n 's/^version=//p' install-v4.sh)
grep -Fxq "version=$version" install.sh
export COPYFILE_DISABLE=1
for target in openwrt-25.12.7-x86_64 immortalwrt-25.12.2-x86_64; do
    (
        cd "$base/$target"
        set -- "ikev2-manager-core-$version.apk" "luci-app-ikev2-manager-$version.apk" install-v4.sh
        for file do test -f "$file" && test ! -L "$file" || exit 1; done
        cmp install-v4.sh "$src/install-v4.sh"
        sha256sum "$@" | cmp - SHA256SUMS
        test ! -L SHA256SUMS
        tar -czf "$out/$target-$version.tar.gz" "$@" SHA256SUMS
    )
done
cd "$out"
open=$(sha256sum openwrt-*.tar.gz | cut -d' ' -f1)
imm=$(sha256sum immortalwrt-*.tar.gz | cut -d' ' -f1)
sed -e "/OpenWrt-25[.]12[.]7)/s/digest=[^ ]*/digest=$open/" \
    -e "/ImmortalWrt-25[.]12[.]2)/s/digest=[^ ]*/digest=$imm/" "$src/install.sh" >install.sh
grep -Fq "digest=$open " install.sh
grep -Fq "digest=$imm " install.sh
sh -n install.sh
sha256sum *.tar.gz install.sh >SHA256SUMS
sha256sum -c SHA256SUMS
