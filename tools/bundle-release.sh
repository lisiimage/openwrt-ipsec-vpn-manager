#!/bin/sh
# SPDX-License-Identifier: MIT
# Input: clean build.sh output per ABI, in subdirectories of $1.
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
cp install.sh "$out/install-unified.sh"
for target in x86_64 aarch64_generic arm_cortex-a15_neon-vfpv4 mipsel_24kc; do
    (
        cd "$base/$target"
        set -- "ikev2-manager-core-$version.apk" "luci-app-ikev2-manager-$version.apk" install-v4.sh
        for file do test -f "$file" && test ! -L "$file" || exit 1; done
        cmp install-v4.sh "$src/install-v4.sh"
        sha256sum "$@" | cmp - SHA256SUMS
        test ! -L SHA256SUMS
        tar -czf "$out/ikev2-manager-$version-$target.tar.gz" "$@" SHA256SUMS
    )
    digest=$(sha256sum "$out/ikev2-manager-$version-$target.tar.gz" | cut -d' ' -f1)
    sed "/ target=$target;/s/digest=[^ ]*/digest=$digest/" "$out/install-unified.sh" >"$out/new.sh"
    mv "$out/new.sh" "$out/install-unified.sh"
    grep -Fq " target=$target; digest=$digest " "$out/install-unified.sh"
done
cd "$out"
sh -n install-unified.sh
sha256sum *.tar.gz install-unified.sh >SHA256SUMS-unified
sha256sum -c SHA256SUMS-unified
