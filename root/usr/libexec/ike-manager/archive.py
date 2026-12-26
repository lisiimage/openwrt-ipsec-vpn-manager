#!/usr/bin/python3
"""Root-only configuration and archive transactions shared by the LuCI wizard."""

import base64
import datetime as dt
import subprocess
import hashlib
import json
import os
import re
import runpy
import secrets
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
HOME = Path("/etc/ike-manager")
STATE = HOME / "state.json"
CONFIG = HOME / "compat.json"
CACHE = Path("/var/run/ike-transfers")
HEADER = b"IPSEC-MANAGER\x00\x02"
LIMIT = 16 * 1024 * 1024
NATIVE = Path(__file__).with_name("ike-archive")
C = runpy.run_path(str(BASE / "libexec/ike-manager/compat.py"))


def pki():
    return runpy.run_path(str(BASE / "sbin/ike-pki"))


def require(ok, reason):
    if not ok:
        raise C["Problem"](reason)


def load(f, default):
    return json.loads(f.read_bytes()) if f.exists() else default


def config():
    return {**C["EMPTY"], **load(CONFIG, {})}


def public(c):
    return {
        k: c.get(k, "")
        for k in (
            "v2",
            "l2tp",
            "xauth",
            "listen",
            "address",
            "pool",
            "lpool",
            "xpool",
            "dns",
            "out",
        )
    } | {"profile": C["profile"](c), "access": c.get("access"), "hasPsk": bool(c["psk"]), "accounts": len(c["users"])}


def native(op, data):
    # Only the mode is visible in argv. Never retry a rejected native archive.
    return subprocess.run([NATIVE, op], input=data, capture_output=True,
                          check=True, timeout=30).stdout


def encrypt(db, c):
    raw = json.dumps(dict(pki=db, config=c), ensure_ascii=False).encode()
    require(len(raw) + len(HEADER) + 28 <= LIMIT, "归档超出 16 MiB")
    if os.path.lexists(NATIVE):
        try:
            sealed = native("seal", raw)
        except (OSError, subprocess.SubprocessError):
            raise C["Problem"]("加密备份失败") from None
        require(len(sealed) == 32 + len(HEADER) + 28 + len(raw)
                and sealed[32:].startswith(HEADER), "备份格式无效")
        return sealed[32:], base64.b64encode(sealed[:32]).decode()
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key = secrets.token_bytes(32)
    iv = secrets.token_bytes(12)
    return HEADER + iv + AESGCM(key).encrypt(iv, raw, HEADER), base64.b64encode(
        key
    ).decode()


def decrypt(blob, key):
    require(len(blob) <= LIMIT, "归档超出 16 MiB")
    try:
        raw_key = base64.b64decode(key.strip(), validate=True)
        if len(raw_key) != 32:
            raise ValueError("Invalid key size")
        if os.path.lexists(NATIVE):
            obj = json.loads(native("open", raw_key + blob))
            if blob.startswith(HEADER):
                return obj["pki"], obj["config"]
            return obj, dict(C["EMPTY"])
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        aes = AESGCM(raw_key)
        if blob.startswith(HEADER):
            raw = blob[len(HEADER) :]
            obj = json.loads(aes.decrypt(raw[:12], raw[12:], HEADER))
            return obj["pki"], obj["config"]
        db = json.loads(aes.decrypt(blob[:12], blob[12:], b"ike-pki-v1"))
        return db, dict(C["EMPTY"])
    except Exception:
        raise C["Problem"]("恢复密钥不匹配或文件已损坏") from None


def bridge(op, c, old=None):
    try:
        proc = subprocess.run(["ucode", str(BASE / "libexec/ike-manager/bridge.uc"), op],
                              input=json.dumps(dict(config=c, old=old)).encode(),
                              capture_output=True, timeout=200)
        result = json.loads(proc.stdout)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise C["Problem"]("无法确认网络配置结果") from None
    require(isinstance(result, dict), "网络配置响应无效")
    require(proc.returncode == 0 and not result.get("error"), result.get("error", "无法应用网络配置"))
    return result


def check_config(c, db):
    require(set(c) <= set(C["EMPTY"]) | {"listen", "access", "profile"}, "配置字段无效")
    require(not c.get("v2") or (db and c["host"] == db["host"]), "服务器身份不匹配")
    result = bridge("check", c)
    c["address"] = result["address"]
    if c["l2tp"] and not config()["l2tp"]:
        require(
            not re.search(r":1701\s", C["run"]("netstat", "-lnu")),
            "UDP 1701 已占用，请先检查系统 xl2tpd",
        )
        require(not result["stockIdle"], "请先在“L2TP/Cisco IPsec管理”页释放系统 L2TP 端口")


def backup():
    require(STATE.exists() or CONFIG.exists(), "没有可备份的配置")
    return encrypt(load(STATE, None), config())


def restore_data(blob, key, digest=None):
    require(
        not STATE.exists() and not CONFIG.exists(), "仅可恢复到空实例，禁止覆盖现有配置"
    )
    db, c = decrypt(blob, key)
    expected = hashlib.sha256(blob).hexdigest()
    if digest is not None:
        require(secrets.compare_digest(digest, expected), "预览后备份文件已变化")
    return dict(restore_payload(db, c, digest is not None), digest=expected)


def restore_payload(db, c, restore):
    require(not STATE.exists() and not CONFIG.exists(), "仅可恢复到空实例，禁止覆盖现有配置")
    p = pki()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    metadata = {}
    if db is not None:
        inv = p["validate"](db, now, True)
        metadata = {k: inv[k] for k in ("host", "fingerprint", "crlNumber")}
        metadata["clients"] = len(inv["clients"])
        metadata["serverExpiry"] = inv["serverExpiry"]
        metadata["revoked"] = len(p["crl_of"](db))
        p["check_version"](db)
        if p["crl_of"](db).next_update_utc <= now:
            p["refresh"](db, now)
    check_config(c, db)
    if restore:
        activate(db, c)
    return dict(ok=True, **metadata, **public(c))


def activate(db, c):
    # The caller holds the same lock used by certificate and account mutations.
    old = config()
    p = pki()
    C["RUN"].mkdir(mode=0o700, exist_ok=True)
    files = [
        STATE,
        CONFIG,
        C["CONF"],
        *(C["RULES"] / chain / "60-ike-compat.nft" for chain in ("input", "output", "forward", "srcnat", "dstnat", "mangle_prerouting")),
        *(C["RUN"] / name for name in ("chap", "options", "lns.conf")),
    ]
    for kind in ("private", "x509", "x509ca", "x509crl"):
        files.append(Path("/etc/swanctl") / kind / "ike-manager.pem")
    previous = {f: f.read_bytes() if f.exists() else None for f in files}
    init = "/etc/init.d/ike-compat"
    enable = False
    if C["enabled"](c):
        status = subprocess.run([init, "enabled"], stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=18).returncode
        require(status in (0, 1), "无法确认服务自启状态")
        enable = status == 1
    attempted = False
    try:
        if db:
            p["publish"](db)
            p["atomic"](STATE, json.dumps(db).encode())
        if C["enabled"](c) or C["enabled"](old):
            if enable:
                attempted = True
                C["run"](init, "enable")
            bridge("apply", c, old)
        p["atomic"](CONFIG, json.dumps(c).encode())
    except Exception:
        failed = False
        for f, raw in previous.items():
            try:
                if raw is None:
                    f.unlink(missing_ok=True)
                else:
                    p["atomic"](f, raw)
            except Exception:
                failed = True
        try:
            bridge("apply", old, c)
        except Exception:
            failed = True
        if attempted:
            try:
                C["run"](init, "disable")
            except Exception:
                failed = True
        if failed:
            raise C["Problem"]("回滚未确认，请检查配置、自启状态、fw4 和 swanctl")
        raise


def configure(q):
    db = load(STATE, None)
    c = q["config"]
    if db:
        require(q["host"] == db["host"], "更换服务器地址请使用服务器换证功能")
    elif q.get("host"):
        with tempfile.TemporaryDirectory(dir=HOME) as d:
            p = pki()
            p["transaction"](dict(op="init", host=q["host"]), Path(d))
            db = load(Path(d) / "state.json", None)
    c["host"] = db["host"] if db else ""
    require(
        db or c["xauth"] or c["l2tp"] or CONFIG.exists(), "请选择协议或填写服务器地址"
    )
    check_config(c, db)
    activate(db, c)
    return {"ok": True}


def transfer(token):
    require(re.fullmatch("[a-f0-9]{48}", token), "传输标识无效")
    f = CACHE / token
    require(f.is_file() and not f.is_symlink(), "传输已过期")
    return f


def network_defaults():
    try:
        interfaces = json.loads(C["run"]("ubus", "call", "network.interface", "dump"))["interface"]
        addresses = C["run"]("ip", "-4", "addr", "show")
        return C["network_info"]("defaults", addresses, interfaces)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, C["Problem"]):
        return dict(devices=[], wan="", lan="", resolver="")


def manage(op, q):
    if op == "validatedArchive":
        return restore_payload(q["db"], q["config"], q["restore"])
    if op == "save":
        return configure(q)
    if op == "backup":
        require(len(list(CACHE.iterdir())) < 8, "临时文件过多，稍后再试")
        blob, key = backup()
        token = secrets.token_hex(24)
        with (CACHE / token).open("xb") as f:
            f.write(blob)
        return dict(token=token, password=key, size=len(blob))
    require(op in ("preview", "restore"), "未知操作")
    f = transfer(q["token"])
    res = restore_data(f.read_bytes(), q["key"], q["digest"] if op == "restore" else None)
    if op == "restore":
        f.unlink()
    return res


if __name__ == "__main__":
    # Called exclusively by the locked setup RPC; no second flock here.
    os.umask(0o077)
    try:
        request = json.load(sys.stdin)
        result = manage(request["op"], request["args"])
    except (C["Problem"], ValueError) as exc:
        result = {"error": str(exc) if isinstance(exc, C["Problem"]) or type(exc) == ValueError
                  else "请求无效"}
    except Exception:
        result = {"error": "操作失败，请检查配置与依赖"}
    print(json.dumps(result, ensure_ascii=False))
