"""Transitional adapter for the Python setup and archive transactions."""

import fcntl
import ipaddress
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

HOME = Path("/etc/ike-manager")
STATE = HOME / "compat.json"
RUN = Path("/var/run/ike-compat")
CONF = Path("/etc/swanctl/conf.d/ike-compat.conf")
RULES = Path("/usr/share/nftables.d/chain-pre")
SESSIONS = Path(__file__).resolve().parents[1] / "ike-manager/sessions"
METHODS = {
    "disconnect": dict(token=""),
    "status": {},
    "releasePort": {},
    "configure": dict(
        l2tp=False, xauth=False, psk="", address="", dns="", lpool="", xpool="", out=""
    ),
    "user": dict(name="", password="", l2tp=False, xauth=False),
    "remove": dict(name=""),
}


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


def put(path, data):
    if not data:
        path.unlink(missing_ok=True)
        return
    if (
        path.exists()
        and path.read_bytes() == data.encode()
        and path.stat().st_mode & 0o077 == 0
    ):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(data.encode())
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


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


def service_config(c):
    fields = ("address", "dns", "lpool", "xpool", "pool", "host", "l2tp", "xauth", "v2")
    cfg = {k: c[k] for k in fields if k in c}
    if c["l2tp"]:
        cfg["lpool"] = str(ipaddress.IPv4Network(c["lpool"]))
    if c.get("v2"):
        cfg["profile"] = profile(c)
    if c["l2tp"] or c["xauth"]:
        cfg["psk"] = c["psk"]
        cfg["users"] = {name: u for name, u in c["users"].items()
                        if (c["l2tp"] and u["l2tp"]) or (c["xauth"] and u["xauth"])}
    try:
        proc = subprocess.run(["ucode", str(SESSIONS.with_name("config.uc"))],
                              input=json.dumps(dict(config=cfg, run=str(RUN))).encode(),
                              capture_output=True, check=True, timeout=4)
        reply = json.loads(proc.stdout)
        files, conf = reply["ppp"], reply["swan"]
        keys = {"chap", "options", "lns.conf"} if c["l2tp"] else set()
        require(isinstance(conf, str) and bool(conf) == enabled(c)
                and isinstance(files, dict) and files.keys() == keys
                and all(isinstance(v, str) for v in files.values()), "服务配置不完整")
        return conf, files
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        raise Problem("生成 VPN 服务配置失败") from None


def swan(c):
    return service_config(c)[0]


def ppp(c):
    return service_config(c)[1]


# Classify before fw4's established-flow and zone accepts. The same device
# can carry both traffic classes on a single-NIC router.
def firewall(c):
    fields = ("address", "dns", "out", "pool", "lpool", "xpool", "l2tp", "xauth", "v2", "access")
    data = {key: c[key] for key in fields if key in c}
    data["profile"] = profile(c) if c.get("v2") else {"proxy": False, "restrict": False}
    if data["profile"]["proxy"]:
        data["targets"] = sorted({c["dns"], *data["profile"]["dnsTargets"].split()})
    result = subprocess.run(["ucode", str(SESSIONS.with_name("firewall.uc"))],
                            input=json.dumps(data).encode(), capture_output=True,
                            check=True, timeout=4)
    rules = json.loads(result.stdout)
    chains = {"input", "output", "forward", "srcnat", "dstnat", "mangle_prerouting"}
    require(isinstance(rules, dict) and rules.keys() == chains
            and all(isinstance(value, str) for value in rules.values()), "防火墙规则不完整")
    return rules


def must_disconnect(c, old, t):
    if t == "v2":
        return old.get("v2") and (
            not c.get("v2") or profile(c) != profile(old) or any(old[k] != c[k] for k in ("address", "pool", "host"))
        )
    return old[t] and (
        not c[t]
        or old["psk"] != c["psk"]
        or old["address"] != c["address"]
        or old["lpool" if t == "l2tp" else "xpool"]
        != c["lpool" if t == "l2tp" else "xpool"]
        or any(
            u[t]
            and (
                not c["users"].get(n, {}).get(t)
                or c["users"][n]["password"] != u["password"]
            )
            for n, u in old["users"].items()
        )
    )


def apply_rules(rendered):
    # Called under the shared configuration lock. Preserve the actual include
    # files, even on first boot when no previous config can regenerate them.
    pending = {RULES / chain / "60-ike-compat.nft": rules for chain, rules in rendered.items()}
    previous = {path: path.read_text() if path.exists() else None for path in pending}
    reload_started = False
    try:
        for path, rules in pending.items():
            put(path, rules)
        run("fw4", "check")
        reload_started = True
        run("fw4", "reload")
    except Exception:
        failed = False
        for path, rules in previous.items():
            try:
                put(path, rules)
            except OSError:
                failed = True
        if failed:
            raise Problem("防火墙文件未完全恢复，请检查规则目录")
        if reload_started:
            try:
                run("fw4", "check")
                run("fw4", "reload")
            except Exception as exc:
                raise Problem("已恢复防火墙文件，运行中规则回滚未确认") from exc
        raise


def reload_services(c, old):
    plan = {t: dict(enabled=bool(c.get(t)), disconnect=bool(must_disconnect(c, old, t)))
            for t in ("l2tp", "xauth", "v2")}
    try:
        result = subprocess.run(["ucode", str(SESSIONS.with_name("reload.uc"))],
                                input=json.dumps(plan).encode(), capture_output=True,
                                check=True, timeout=90)
        reply = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise Problem("无法确认 strongSwan 服务状态") from None
    require(isinstance(reply, dict), "服务状态响应无效")
    require(reply.get("ok") is True, reply.get("error", "服务加载失败"))


def lns(op, address=""):
    try:
        proc = subprocess.run(["ucode", str(SESSIONS.with_name("lns.uc")), op, address],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=35)
        result = json.loads(proc.stdout)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise Problem("无法确认 L2TP 服务状态") from None
    require(isinstance(result, dict), "L2TP 服务响应无效")
    require(proc.returncode == 0 and result.get("ok") is True,
            result.get("error", "L2TP 服务操作失败"))


def deploy(c, old):
    rendered = firewall(c)
    conf, files = service_config(c)
    previous = ppp(old) if old["l2tp"] else {}
    changed = must_disconnect(c, old, "l2tp") or any(
        files.get(k) != previous.get(k) for k in ("lns.conf", "options")
    )
    if files and (RUN / "lns.conf").exists():
        changed = changed or (RUN / "lns.conf").read_text() != files["lns.conf"]
    if changed or not files:
        lns("stop")
    for k in ("chap", "options", "lns.conf"):
        put(RUN / k, files.get(k))
    apply_rules(rendered)
    if files:
        lns("guard", c["address"])
    put(CONF, conf)
    reload_services(c, old)
    if files:
        lns("start", c["address"])


def session_request(*args):
    try:
        raw = subprocess.check_output([str(SESSIONS), "compat", *args],
                                      stdin=subprocess.DEVNULL, timeout=20)
        result = json.loads(raw)
        if isinstance(result, dict):
            return result
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    return {"error": "无法核实会话状态"}


def live():
    def attempt(*cmd):
        try:
            return run(*cmd)
        except Exception:
            return ""

    conns = attempt("swanctl", "--list-conns")
    rows = session_request().get("rows")
    try:
        log = run("logread")
        log_error = False
    except (Problem, OSError, subprocess.SubprocessError):
        log = ""
        log_error = True
    lines = [
        line
        for line in log.splitlines()
        if re.search(
            r"ike-(?:compat|setup)(?:\[\d+\])?:|pppd\[\d+\]: (?:Peer .* authenticated|Peer .* failed CHAP authentication|.*authentication failed)|ipsec: .*?(?:XAuth|IKE_SA im-)",
            line,
        )
    ]
    return dict(
        l2tpUp="im-l2tp:" in conns
        and "running" in attempt("/etc/init.d/ike-lns", "status").split(),
        xauthUp="im-xauth:" in conns,
        rows=rows, sessions=None if rows is None else sum(not row["pending"] for row in rows),
        logError=log_error,
        log="\n".join(lines[-30:]),
    )


def stock_idle():
    # Only the unused stock OpenWrt service is eligible for explicit handoff.
    try:
        sections = [
            x.strip()
            for x in Path("/etc/xl2tpd/xl2tpd.conf").read_text().splitlines()
            if x.strip().startswith("[")
        ]
        uci = run("uci", "-q", "show", "xl2tp")
        net = run("uci", "-q", "show", "network")
        return (
            sections == ["[global]"]
            and "xl2tp.globals.use_legacy_config='1'" in uci
            and not re.search(r"=(?:lac|lns|secret)$", uci, re.M)
            and ".proto='l2tp'" not in net
            and subprocess.call(
                ["/etc/init.d/xl2tpd", "enabled"], stdout=subprocess.DEVNULL
            )
            == 0
        )
    except Exception:
        return False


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


def main(op, q):
    HOME.mkdir(mode=0o700, exist_ok=True)
    RUN.mkdir(mode=0o700, exist_ok=True)
    with (HOME / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = json.loads(STATE.read_bytes()) if STATE.exists() else EMPTY
        if op == "disconnect":
            token = q.get("token")
            require(isinstance(token, str) and re.fullmatch(
                r"(?:p-[0-9]+-[0-9]+|i-[0-9]+-[0-9a-f]{16})", token), "会话标识无效")
            return session_request(token)
        if op == "releasePort":
            require(
                not old["l2tp"] and stock_idle(),
                "检测到现有配置或系统服务未启用，未更改",
            )
            run("/etc/init.d/xl2tpd", "stop")
            run("/etc/init.d/xl2tpd", "disable")
            return {"ok": True}
        if op == "status":
            return {
                **{
                    k: old[k]
                    for k in (
                        "address",
                        "dns",
                        "out",
                        "lpool",
                        "xpool",
                        "xauth",
                        "l2tp",
                    )
                },
                **live(),
                "listen": old.get("listen", old["address"]),
                "stockIdle": not old["l2tp"] and stock_idle(),
                "hasPsk": bool(old["psk"]),
                "users": [
                    dict(name=n, l2tp=u["l2tp"], xauth=u["xauth"])
                    for n, u in old["users"].items()
                ],
            }
        c = json.loads(json.dumps(old))
        if op == "configure":
            c["listen"] = q["address"]
            for k in METHODS[op]:
                if k == "out" and "access" in old:
                    continue
                if k != "psk" or q.get(k):
                    c[k] = q[k]
        elif op == "user":
            name = q["name"]
            c["users"][name] = dict(
                password=q.get("password")
                or old["users"].get(name, {}).get("password", ""),
                l2tp=q["l2tp"],
                xauth=q["xauth"],
            )
        elif op == "remove":
            require(q["name"] in c["users"], "用户不存在")
            del c["users"][q["name"]]
        else:
            require(op in ("boot", "rebind"), "未知操作")
        if op == "boot" and not enabled(old):
            return {"ok": True}
        if op == "rebind" and (
            not enabled(c) or c.get("listen", c["address"]) == c["address"]
        ):
            return {"ok": True}
        resolve(c)
        if op == "rebind" and c["address"] == old["address"]:
            return {"ok": True}
        validate(c)
        if c["l2tp"] and not old["l2tp"]:
            require(
                not re.search(r":1701\s", run("netstat", "-lnu")),
                "UDP 1701 已占用，请先检查其他 L2TP 服务",
            )
            require(
                subprocess.call(
                    ["/etc/init.d/xl2tpd", "enabled"], stdout=subprocess.DEVNULL
                )
                != 0,
                "请先检查并停用独立 xl2tpd 自启，避免重启后端口冲突",
            )
        if op not in ("boot", "rebind") and enabled(c):
            run("/etc/init.d/ike-compat", "enable")
        if enabled(c) or enabled(old):
            try:
                deploy(c, old)
                if c != old:
                    put(STATE, json.dumps(c))
            except Exception:
                try:
                    deploy(old, c)
                except Exception as exc:
                    raise Problem("配置应用失败，服务回滚未确认，请检查 fw4 和 swanctl") from exc
                raise
        elif c != old:
            put(STATE, json.dumps(c))
        return {"ok": True}
