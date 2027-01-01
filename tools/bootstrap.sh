#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
umask 077
command -v usign >/dev/null || { echo '缺少 usign，请使用 README 的 GitHub 固定摘要命令。' >&2; exit 1; }
dir=$(mktemp -d /tmp/ike-bootstrap.XXXXXX)
trap 'rm -rf "$dir"' EXIT
cd "$dir"
cat >key <<'KEY'
untrusted comment: ikevpn release key
RWT/jX8lZsxucuWXvvfF3oQn4h8NJlDYe6CFxqQ7XP37eeq42RD15mUK
KEY
# Single envelope avoids mixing a cached signature with another release.
for delay in 0 2 5; do
    sleep "$delay"
    if wget -T 15 -O envelope https://gitlab.com/lisiimage/ikevpn/-/raw/main/installer.signed; then
        head -n 2 envelope >sig
        sed '1,2d' envelope >installer
        if usign -V -p key -m installer -x sig; then
            sh installer "$@"
            exit 0
        fi
        echo 'E_SIGNATURE 安装器签名无效，已停止。' >&2
        exit 1
    fi
done
echo 'E_ENTRY 安装器下载失败，请使用 README 的 GitHub 备用命令。' >&2
exit 1
