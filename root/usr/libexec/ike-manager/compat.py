"""Transitional adapter for the Python setup and archive transactions."""

import json
import re
import subprocess
from pathlib import Path

HOME = Path("/etc/ike-manager")
STATE = HOME / "compat.json"
RUN = Path("/var/run/ike-compat")
CONF = Path("/etc/swanctl/conf.d/ike-compat.conf")
RULES = Path("/usr/share/nftables.d/chain-pre")
SESSIONS = Path(__file__).resolve().parents[1] / "ike-manager/sessions"


def enabled(c):
    return c.get("v2", False) or c["l2tp"] or c["xauth"]


EMPTY = dict(
    v2=False,
    pool="10.218.12.0/24",
    host="",
    l2tp=False,
    xauth=False,
    psk="",
    address="",
    dns="",
    lpool="10.218.10.0/24",
    xpool="10.218.11.0/24",
    out="",
    users={},
)


class Problem(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Problem(reason)


def run(*cmd):
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=18)
    if p.returncode:
        raise Problem("执行失败 " + Path(cmd[0]).name)
    return p.stdout.decode(errors="replace")




def detected_proxy():
    if not Path("/etc/config/homeproxy").is_file():
        return {}
    keys = dict(dnsPort="dns_port", tcpPort="redirect_port", udpPort="tproxy_port", mark="tproxy_mark")
    try:
        return {k: int(run("uci", "-q", "get", "homeproxy.infra." + option).strip(), 0)
                for k, option in keys.items()}
    except (OSError, ValueError, Problem):
        return {}


def checked_profile(op, c, facts=None):
    try:
        response = subprocess.run(["ucode", str(SESSIONS.with_name("validate.uc")), op],
                                  input=json.dumps(dict(config=c, facts=facts)).encode(),
                                  capture_output=True, check=True, timeout=4)
        result = json.loads(response.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise Problem("无法执行配置校验") from None
    require(isinstance(result, dict), "校验响应无效")
    require(isinstance(result.get("profile"), dict), result.get("error", "配置无效"))
    return result["profile"]


def profile(c):
    fields = ("profile", "v2", "pool", "access")
    return checked_profile("profile", {k: c[k] for k in fields if k in c})


def validate(c):
    facts = {}
    if enabled(c):
        raw = run("ip", "-4", "addr", "show")
        policy = c.get("access")
        devices = [c.get("out"), policy.get("lan") if isinstance(policy, dict) else None]
        advanced = c.get("profile")
        facts = dict(
            addresses=re.findall(r"inet ([0-9.]+)(?:/| peer )", raw),
            devices=[dev for dev in devices if isinstance(dev, str)
                     and re.fullmatch(r"[a-zA-Z0-9_.-]{1,15}", dev)
                     and dev not in (".", "..") and (Path("/sys/class/net") / dev).is_dir()],
            routes=run("ip", "-4", "route", "show"),
            pools=run("swanctl", "--list-pools", "--raw"),
            proxy=detected_proxy() if c.get("v2") and isinstance(advanced, dict)
                  and advanced.get("proxy") else {},
        )
    checked_profile("validate", c, facts)




def network_info(op, addresses, interfaces=None):
    data = dict(addresses=addresses)
    if interfaces is not None:
        # Do not forward unrelated ubus data or credentials to the renderer.
        fields = ("interface", "l3_device", "up", "dns-server")
        data["interfaces"] = [{k: item.get(k) for k in fields} for item in interfaces]
    try:
        reply = subprocess.run(["ucode", str(SESSIONS.with_name("network.uc")), op],
                               input=json.dumps(data).encode(), capture_output=True,
                               check=True, timeout=3)
        return json.loads(reply.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise Problem("无法读取网络状态") from exc


def resolve(c):
    target = c.get("listen", c["address"])
    if not enabled(c):
        return
    if (
        re.fullmatch(r"[a-zA-Z0-9_.-]{1,15}", target)
        and target not in (".", "..")
        and (Path("/sys/class/net") / target).is_dir()
    ):
        snapshot = run("ip", "-4", "addr", "show", "dev", target)
        ip = network_info("resolve", snapshot)["address"]
        require(ip, "监听设备必须有且仅有一个有效 IPv4 地址")
        c["address"] = ip
    else:
        c["address"] = target
