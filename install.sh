#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
umask 077
fail() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ -f /etc/openwrt_release ] && command -v apk >/dev/null || fail 'Requires root on an apk-based OpenWrt system'
if [ "$#" = 1 ] && [ "$1" = remove ]; then
    apk info -e ikev2-manager-core >/dev/null && [ -x /usr/libexec/ike-manager/package ] || fail 'No v4 installation detected'
    apk del luci-app-ikev2-manager ikev2-manager-core
    echo 'Protected state retained in /etc/ike-manager.'
    exit 0
fi
mode=${1:-install}
[ "$#" -le 1 ] && { [ "$mode" = install ] || [ "$mode" = check ]; } || fail "Usage: sh install.sh [check|remove]"
. /etc/openwrt_release
case "${DISTRIB_ID:-}-${DISTRIB_RELEASE:-}" in
    OpenWrt-25.12.[0-7]|ImmortalWrt-25.12.[0-2]) ;;
    *) fail 'Supported firmware: OpenWrt 25.12.0-25.12.7 or ImmortalWrt 25.12.0-25.12.2' ;;
esac
machine=$(uname -m)
case "${DISTRIB_ARCH:-}:$machine" in
    aarch64_cortex-a72:aarch64) target=aarch64_cortex-a72; digest=96783d9b3aaa9d5bdf070de7fe1ab6195a1c0c2ba76046c95d062c1480a2bdc0 ;;
    aarch64_generic:aarch64) target=aarch64_generic; digest=a17bed7e09ea7e38cf85d880a2be73f98e7e360eeac4e60e4512b910237dc17d ;;
    arm_cortex-a15_neon-vfpv4:armv7l) target=arm_cortex-a15_neon-vfpv4; digest=854af8e7b17ddee6945ffc9c4184e7a07a5e782e57b0f1cce033e3b07bb4ac2b ;;
    mipsel_24kc:mips) target=mipsel_24kc; digest=8e2732d20f74aae247d2fb0dbe45cb2b30ff33250d903ab61471ad6684ec6ad1 ;;
    x86_64:x86_64) target=x86_64; digest=72374d58cdc6b7a05b13416cf84ff00ed1b4801dc225ecd7bf4fcf5631bc2b14 ;;
    *) fail "Unsupported package ABI or CPU architecture: ${DISTRIB_ARCH:-unknown} / $machine" ;;
esac
version=4.0.2-r7
release=v4.0.2-r7
work=$(mktemp -d /tmp/ike-install.XXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
export LC_ALL=C
warn() { echo "提示：$*" >&2; }
echo "[1/5] 系统 $DISTRIB_ID $DISTRIB_RELEASE · $target · 安装版本 $version"
for tool in wget sha256sum tar awk df; do
    command -v "$tool" >/dev/null || fail "E_TOOL 缺少 $tool"
done
free_kb() { df -Pk "$1" | awk 'END {print $4+0}'; }
disk=$(free_kb /usr)
ram=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo 2>/dev/null || :)
echo "[2/5] 可写分区可用 ${disk} KiB，内存可用 ${ram:-未知} KiB"
[ "$(free_kb /tmp)" -ge 8192 ] || fail 'E_TMP /tmp 可用空间不足 8 MiB'
if apk info -e ikev2-manager-core >/dev/null 2>&1; then
    [ "$disk" -ge 69632 ] || warn '升级可用空间不足 68 MiB，请核对新增依赖所需空间'
else
    [ "$disk" -ge 69632 ] || fail 'E_SPACE 全新安装请预留至少 68 MiB'
fi
[ -z "$ram" ] || [ "$ram" -ge 32768 ] || warn '可用内存低于 32 MiB，建议先释放内存'
[ "$(date +%Y)" -ge 2026 ] || warn '系统时间可能异常，请检查 NTP 和 HTTPS 证书'
echo '[3/5] 检查默认出口与公网 IPv4（只诊断，不修改网络）'
ipv4() {
    awk -F. 'NR!=1 || NF!=4 {bad=1}
    {for(i=1;i<=NF;i++) if($i!~/^[0-9]+$/ || length($i)>3 || $i>255 || $i~/^0[0-9]/) bad=1}
    END {exit (NR!=1 || bad || $1<1 || $1==127 || $1>=224 || ($1==169 && $2==254))}'
}
kind() {
    awk -F. '{if ($1==100 && $2>=64 && $2<=127) print "shared"
      else if ($1==10 || ($1==172 && $2>=16 && $2<=31) || ($1==192 && $2==168)) print "private"
      else print "other"}'
}
route=$(ip -4 route get 1.1.1.1 2>/dev/null | head -n 1)
wan=$(echo "$route" | awk '{for(i=1;i<NF;i++) if($i=="src") print $(i+1)}')
iface=$(echo "$route" | awk '{for(i=1;i<NF;i++) if($i=="dev") print $(i+1)}')
public=
if echo "$wan" | ipv4; then
    echo "出口接口 $iface，本机 IPv4 $wan"
    if [ "${IKE_SKIP_IP:-0}" != 1 ]; then
        for host in api.ipify.org ipv4.icanhazip.com; do
            if (ulimit -f 2; wget -4 -q -T 5 -O ip "https://$host") &&
                ipv4 <ip && [ "$(kind <ip)" = other ]; then
                public=$(cat ip)
                echo "外部观测 IPv4 $public（可能受代理或多 WAN 影响）"
                break
            fi
        done
    fi
    case "$(echo "$wan" | kind)" in
        shared) warn '疑似运营商 CGNAT，请确认是否有公网入站映射' ;;
        private) warn '上级 NAT 或旁路由，请检查上级 UDP 500、4500 转发' ;;
        *) if [ "$wan" = "$public" ]; then echo '出口地址一致，仍需从外网验证 UDP 500、4500'
           elif [ -n "$public" ]; then warn '出口不一致，可能有上游 NAT、代理或多 WAN'; fi ;;
    esac
    [ -n "$public" ] || warn '未确认公网 IPv4，请检查 DNS、代理或外部查询设置'
else
    warn '未识别 IPv4 默认出口，请检查路由'
fi
echo '[4/5] 下载并校验正式安装包'
name=ikev2-manager-$version-$target.tar.gz
start=$(date +%s)
download() {
    for delay in 0 2 5; do
        left=$((90 - $(date +%s) + start - delay))
        [ "$left" -gt 0 ] || return 1
        [ "$left" -le 15 ] || left=15
        sleep "$delay"
        echo "下载源 $1"
        rm -f bundle.tar.gz
        if (ulimit -f 8192; wget -T "$left" -O bundle.tar.gz "$2/$name") 2>log; then
            if [ "$(sha256sum bundle.tar.gz | cut -d' ' -f1)" = "$digest" ]; then
                origin=$1
                return 0
            fi
            rm -f bundle.tar.gz
            warn "$1 Archive checksum mismatch，已丢弃"
            return 1
        fi
        tail -n 2 log >&2
        grep -Eq 'HTTP (error )?(403|404)|ERROR (403|404)' log && return 1
    done
    return 1
}
download GitLab "https://gitlab.com/api/v4/projects/90975197/packages/generic/ikevpn/$version" ||
download GitHub "https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/$release" ||
fail 'E_DOWNLOAD 双源下载或校验失败，请检查 DNS、网络、时间或使用本地包'
tar -xzf bundle.tar.gz
sha256sum -c SHA256SUMS || fail 'E_HASH 包内文件校验失败'
set -- "./ikev2-manager-core-$version.apk" "./luci-app-ikev2-manager-$version.apk"
if [ -f /lib/apk/db/lock ] && command -v flock >/dev/null; then
    count=0
    until (flock -n 9) 9</lib/apk/db/lock; do
        [ "$count" -lt 30 ] || fail 'E_LOCK APK 正忙，请稍后再试'
        count=$((count + 1))
        sleep 1
    done
fi
if [ "$mode" = check ]; then
    echo '[5/5] 仅检查，模拟 APK 依赖解析（使用已有索引）'
    apk add --simulate --no-network --allow-untrusted "$@" || fail 'E_APK 模拟失败，请检查软件源索引及剩余空间'
    echo "检查通过 $version · $origin · SHA-256 正确，未安装"
    exit 0
fi
echo '[5/5] 更新软件源、安装依赖并验证管理接口'
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)" ||
    fail 'E_INSTALL 请按上方错误检查 APK 软件源、空间、已有配置及 logread'
/usr/libexec/ike-manager/package ready || fail 'E_RPC 管理接口未就绪，请检查 logread'
echo "安装成功 $version · $target · $origin · SHA-256 正确 · RPC 已就绪"
lan=$(ubus call network.interface.lan status 2>/dev/null | jsonfilter -e '@["ipv4-address"][0].address' 2>/dev/null || :)
https=$(uci -q get uhttpd.main.listen_https || :)
port=$(echo "$https" | awk -v ip="$lan" '{for(i=1;i<=NF;i++){split($i,a,":");if(a[1]=="0.0.0.0" || a[1]==ip){print a[2];exit}}}')
if echo "$lan" | ipv4 && [ -n "$port" ]; then
    echo "管理地址 https://$lan:$port/"
else
    warn '请核对 LuCI 的 HTTPS 监听地址和端口'
fi
echo '进入 VPN → IPsec VPN 管理，已有配置请核对状态，新用户请运行初始化向导。'
