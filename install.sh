#!/bin/sh
# OpenWrt 25.12 / apk. Usage: sh install.sh [local.apk sha256] or sh install.sh remove
set -eu
umask 077
pkg=luci-app-ikev2-manager
version=3.4.0-r1
expected=9ed22c924981c6298b460d0906ac59cf44506e0007eb206ae4799bd11f319c7a
base=https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v$version
fail() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ -f /etc/openwrt_release ] && command -v apk >/dev/null || fail "Requires OpenWrt with apk, as root"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if [ "${1:-}" = remove ]; then
    [ -x /usr/libexec/rpcd/ike.setup ] || fail "Manager is not installed"
    /etc/init.d/ike-pki stop 2>/dev/null || true
    /etc/init.d/ike-compat stop 2>/dev/null || true
    /usr/libexec/rpcd/ike.setup retire || { /etc/init.d/ike-pki start; exit 1; }
    /etc/init.d/ike-pki disable
    /etc/init.d/ike-compat disable
    apk del "$pkg"
    rm -f /tmp/luci-indexcache*
    /etc/init.d/rpcd restart
    echo "Removed. Protected state retained in /etc/ike-manager."
    exit 0
fi
echo "IPsec VPN Manager $version"
if [ -s /etc/ike-manager/compat.json ]; then
    echo "Upgrade / 升级期间 L2TP 可能断开。L2TP clients may need to reconnect."
fi
if [ "$#" = 0 ]; then
    wget -O "$tmp/$pkg.apk" "$base/$pkg-$version.apk"
elif [ "$#" = 2 ]; then
    cp "$1" "$tmp/$pkg.apk"
    expected=$2
else
    fail "Usage: sh install.sh [local.apk sha256 | remove]"
fi
[ "$(sha256sum "$tmp/$pkg.apk" | cut -d' ' -f1)" = "$expected" ] || fail "SHA-256 mismatch"
[ "$(df -Pk / | awk 'END {print $4}')" -gt 65536 ] || fail "Requires 64 MiB free space"
# Never silently replace locally edited renderers. An explicit site import
# understands only the old IKEv2 range, compatibility and dedicated fw4 files.
site=${IPSEC_SITE_DIR:-}
if [ -x /usr/libexec/rpcd/ike.compat ]; then
    apk audit --system /usr/libexec/rpcd/ >"$tmp/audit" || fail 'Cannot check installed files'
    if grep -q 'rpcd/ike.compat$' "$tmp/audit" && [ -z "$site" ]; then
        fail 'Local changes detected / 检测到手工补丁，请先阅读升级说明，未覆盖文件'
    fi
fi
if [ -n "$site" ]; then
    python3 - "$site" "$tmp" <<'PY'
import ipaddress, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
site, tmp = map(Path, sys.argv[1:])
def check(ok):
    if not ok:
        sys.exit("Unsupported site rules / 无法安全导入旧规则，请手工核对")
check(site.is_absolute() and site.resolve() == site and site.stat().st_uid == 0)
state = Path("/etc/ike-manager/compat.json")
conf = Path("/etc/swanctl/conf.d/ike-compat.conf").read_text()
c = json.loads(state.read_bytes())
check(c.get("v2") and "profile" not in c and c["access"]["home"] and c["access"]["internet"])
def match(pattern, text):
    m = re.fullmatch(pattern, text)
    check(m)
    return m.groups()
pool = re.search(r"im-v2pool\s*\{\s*addrs = ([0-9.-]+)", conf)
local = re.search(r"im-v2\s*\{[^{}]*local_addrs = ([0-9.,]+)", conf)
check(pool and local and "mobike = no" in conf and "encap = yes" in conf and "life_time = 24h" in conf)
first, last = match(r"([0-9.]+)-([0-9.]+)",pool[1])
net = ipaddress.IPv4Network(c["pool"])
check(net.network_address < ipaddress.IPv4Address(first) <= ipaddress.IPv4Address(last) < net.broadcast_address)
primary, extra = match(r"([0-9.]+),([0-9.]+)",local[1])
check(primary == c["address"] and str(ipaddress.IPv4Address(extra)) == extra)
def lines(name):
    f = site / (name+".nft")
    check(f.is_file() and not f.is_symlink() and f.stat().st_uid == 0)
    return [line.strip() for line in f.read_text().splitlines() if line.strip() and not line.lstrip().startswith("#")]
src = "ipsec in reqid 27103 ip saddr "+pool[1]+" "
dns, inp, mss = map(lines, ("dstnat","input","mss"))
check(len(dns)==len(mss)==1 and len(inp)==5)
check(all(x.startswith(src) for x in [dns[0],mss[0],*inp[:3]]))
check(inp[3:]==["ipsec in reqid 27103 ct state { established, related } accept","ipsec in reqid 27103 counter drop"])
targets, port = match(r"ip daddr \{ ([0-9., ]+) \} meta l4proto \{ tcp, udp \} th dport 53 counter redirect to :([0-9]+)",dns[0][len(src):])
check(inp[0]==src+"ct status dnat ct original proto-dst 53 meta l4proto { tcp, udp } th dport "+port+" counter accept")
tcp, = match(r"ct status dnat tcp dport ([0-9]+) counter accept", inp[1][len(src):])
mark, = match(r"meta mark (0x[0-9a-fA-F]+|[0-9]+) meta l4proto udp counter accept", inp[2][len(src):])
size, = match(r"tcp flags syn tcp option maxseg size > ([0-9]+) counter tcp option maxseg size set \1",mss[0][len(src):])
check(lines("srcnat")==["ipsec out reqid 27103 counter return"] and not lines("forward"))
ips = [str(ipaddress.IPv4Address(x.strip())) for x in targets.split(",")]
check(c["dns"] in ips)
ips.remove(c["dns"])
def hp(k):
    return int(subprocess.check_output(["uci","-q","get","homeproxy.infra."+k]).strip(),0)
check((int(port),int(tcp),int(mark,0))==(hp("dns_port"),hp("redirect_port"),hp("tproxy_mark")))
c["profile"] = dict(first=first,last=last,extra=extra,legacy=True,restrict=True,proxy=True,
                    dnsPort=int(port),tcpPort=int(tcp),udpPort=hp("tproxy_port"),mark=int(mark,0),
                    mss=int(size),dnsTargets=" ".join(ips))
backup = Path(tempfile.mkdtemp(prefix="ipsec-before-upgrade-",dir="/root"))
for f in [state,Path("/usr/libexec/rpcd/ike.compat"),*(site/(x+".nft") for x in ("dstnat","input","mss","srcnat"))]:
    shutil.copyfile(f,backup/f.name)
(tmp/"backup").write_text(str(backup))
(tmp/"config").write_text(json.dumps(c))
print("Protected copy / 旧配置副本",backup)
PY
fi
if [ -s /etc/ike-manager/compat.json ]; then
    cp /etc/ike-manager/compat.json "$tmp/original"
fi
new_lns=0
command -v xl2tpd >/dev/null || new_lns=1
echo "Installing dependencies / 正在安装依赖，请勿关闭终端"
apk update
# Keep the previous renderer available if dependency or profile checks stop
# a site upgrade before the new rules have been activated.
if [ -s "$tmp/config" ]; then
    backup=$(cat "$tmp/backup")
    restore_renderer() {
        cp "$backup/ike.compat" /usr/libexec/rpcd/ike.compat
        chmod 755 /usr/libexec/rpcd/ike.compat
        rm -rf "$tmp"
    }
    trap restore_renderer EXIT
fi
apk add --allow-untrusted "$tmp/$pkg.apk"
if [ "$new_lns" = 1 ]; then
    /etc/init.d/xl2tpd stop
    /etc/init.d/xl2tpd disable
fi
for path in /usr/libexec/ike-manager /usr/libexec/rpcd; do
    [ -d "$path" ] && [ ! -L "$path" ] && chown root:root "$path"
done
/etc/init.d/swanctl enable
/etc/init.d/swanctl running || /etc/init.d/swanctl start
n=0
until swanctl --stats >"$tmp/stats" 2>/dev/null; do
    n=$((n+1))
    [ "$n" -le 15 ] || fail 'charon not ready, check logread'
    sleep 1
done
grep -q xauth-generic "$tmp/stats" || fail 'Schedule a swanctl restart to activate new plugins, then rerun'
/etc/init.d/ike-pki enable
/etc/init.d/ike-compat enable
if [ -s /etc/ike-manager/state.json ]; then
    echo '{"op":"refresh"}' | /usr/sbin/ike-pki
fi
if [ -s "$tmp/original" ]; then
    cmp -s "$tmp/original" /etc/ike-manager/compat.json || fail 'Configuration changed during upgrade / 配置已变更，请核对'
fi
if [ -s "$tmp/config" ]; then
    python3 - "$tmp/config" <<'PY'
import json,runpy,sys
from pathlib import Path
helper=Path("/usr/libexec/ike-manager/compat.py")
m=runpy.run_path(str(helper) if helper.exists() else "/usr/libexec/rpcd/ike.compat")
c=json.load(open(sys.argv[1]))
m["resolve"](c)
m["validate"](c)
PY
    rollback_site() {
        for f in dstnat input mss srcnat; do cp "$backup/$f.nft" "$site/$f.nft"; done
        cp "$backup/compat.json" /etc/ike-manager/compat.json
        cp "$backup/ike.compat" /usr/libexec/rpcd/ike.compat
        /usr/libexec/rpcd/ike.compat boot >/dev/null || true
        rm -rf "$tmp"
    }
    for f in dstnat input mss srcnat; do
        cmp -s "$site/$f.nft" "$backup/$f.nft" || fail 'Site rules changed during upgrade'
    done
    trap rollback_site EXIT
    for f in dstnat input mss srcnat; do echo '# Managed by ike.compat' >"$site/$f.nft"; done
    cp "$tmp/config" /etc/ike-manager/compat.json.next
    mv /etc/ike-manager/compat.json.next /etc/ike-manager/compat.json
fi
if [ -s /etc/ike-manager/compat.json ]; then
    /usr/libexec/rpcd/ike.compat boot | grep -q '"ok": true' || fail 'Check network bindings and swanctl'
fi
trap 'rm -rf "$tmp"' EXIT
if /etc/init.d/ike-pki running; then /etc/init.d/ike-pki restart; else /etc/init.d/ike-pki start; fi
rm -f /tmp/luci-indexcache*
/etc/init.d/rpcd restart
sleep 2
for object in ike.setup ike.manager ike.compat; do
    ubus list "$object" | grep -Fxq "$object" || fail "rpcd not ready: $object"
done
[ -x /usr/libexec/ike-manager/sessions ] && [ -s /www/luci-static/resources/view/ike-tabs.js ] || fail 'Incomplete installation'
echo 'Ready. HTTPS LuCI → VPN → IPsec VPN 管理 → 初始化向导 (Setup)'
echo 'Refresh or sign in again. HTTP is view-only. / 请刷新或重新登录，HTTP 仅可查看。'
