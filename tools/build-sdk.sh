#!/usr/bin/env bash
# Build a single ABI on a clean Ubuntu runner.
set -euo pipefail
abi=$1
suffix=musl
case "$abi" in
  x86_64) target=x86/64; hash=361302a2b1b006e4391155ad604f14f394f6e2d7ce6e196a959c786158e5dde7 ;;
  aarch64_generic) target=armsr/armv8; hash=ad105188a7a5152096a49123c679d0a2ffdb921dedb3c0d048b726568abf4d34 ;;
  aarch64_cortex-a72) target=bcm27xx/bcm2711; hash=8b3a13f5ab99037556db6bd52e3c0e337b44f817d222e65cddde322cf31c4d50 ;;
  arm_cortex-a15_neon-vfpv4) target=armsr/armv7; suffix=musl_eabi; hash=ba9e4b8533b7cae0c838258ea6dc57248ed781c3cc5ab703c3ea6d090b5d141d ;;
  mipsel_24kc) target=malta/le; hash=31c8b79b60bf0062b29cad353da93419c68d00a6f50e471cbfa7ed4e38272908 ;;
  *) exit 2 ;;
esac
export SDK="$RUNNER_TEMP/sdk" OUT_DIR="$PWD/builds/$abi"
mkdir "$SDK"
archive="openwrt-sdk-25.12.7-${target//\//-}_gcc-14.3.0_$suffix.Linux-x86_64.tar.zst"
(
  cd "$SDK"
  curl -fsSL --retry 4 "https://downloads.openwrt.org/releases/25.12.7/targets/$target/$archive" -o sdk.tar.zst
  echo "$hash  sdk.tar.zst" | sha256sum -c -
  tar --zstd -xf sdk.tar.zst --strip-components=1
  if [ "${2:-}" = extract-only ]; then exit 0; fi
  ./scripts/feeds update base packages luci
  ./scripts/feeds install openssl strongswan xl2tpd luci-base rpcd firewall4 ucode jsonfilter ppp
  make defconfig
)
if [ "${2:-}" = extract-only ]; then exit 0; fi
sh build.sh
"$SDK/staging_dir/host/bin/apk" adbdump "$OUT_DIR"/ikev2-manager-core-*.apk | grep -Fx "  arch: $abi"
