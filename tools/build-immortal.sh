#!/usr/bin/env bash
# Dedicated ImmortalWrt SDK in an ephemeral CI runner.
set -euo pipefail
src=$PWD/review
sdk="$RUNNER_TEMP/immortal-sdk"
mkdir "$sdk"
cd "$sdk"
curl -fsSL --retry 4 https://downloads.immortalwrt.org/releases/25.12.2/targets/x86/64/immortalwrt-sdk-25.12.2-x86-64_gcc-14.3.0_musl.Linux-x86_64.tar.zst -o sdk.tar.zst
echo '4d4631f134c2f27215a91aa7ef5bf9a01ea96c2450d3b8a5c38048c32462ac60  sdk.tar.zst' | sha256sum -c -
tar --zstd -xf sdk.tar.zst --strip-components=1
./scripts/feeds update base packages luci
core=ikev2-manager-core
ui=luci-app-ikev2-manager
cp -R "$src/packages/net/$core" "package/$core"
mkdir -p package/imm-luci/applications
cp -R "$src/luci/applications/$ui" package/imm-luci/applications/
cp feeds/luci/luci.mk package/imm-luci/
./scripts/feeds install openssl strongswan xl2tpd luci-base rpcd firewall4 ucode jsonfilter ppp
printf 'CONFIG_PACKAGE_%s=m\n' "$core" "$ui" > .config
make defconfig
make -j2 "package/$core/compile" V=s
make -j2 package/feeds/luci/luci-base/host/compile V=s
make -j2 NO_DEPS=1 "package/imm-luci/applications/$ui/compile" V=s
for pkg in "$core" "$ui"; do
  file=$(find bin/packages -name "$pkg-${TAG#v}.apk" -type f)
  test -f "$file"
  sha256sum "$file" >> "$src/SDK-SHA256SUMS"
done
