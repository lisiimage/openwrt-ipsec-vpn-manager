"""Optional OpenWrt test: isolated charon, private mounts, no external interfaces."""
import ctypes
import json
import os
from pathlib import Path
import runpy
import secrets
import subprocess
import tempfile
import time

BASE = Path("/etc/swanctl")
SOCKET = Path("/var/run/charon.vici")


def isolate():
    before = [os.stat("/proc/self/ns/" + kind).st_ino for kind in ("mnt", "net")]
    os.unshare(os.CLONE_NEWNS | os.CLONE_NEWNET)
    for kind, inode in zip(("mnt", "net"), before):
        if os.stat("/proc/self/ns/" + kind).st_ino == inode:
            raise RuntimeError("namespace not isolated")
    libc = ctypes.CDLL(None, use_errno=True)

    def mount(source, dest, fs, flags, data):
        if libc.mount(source, dest, fs, ctypes.c_ulong(flags), data):
            raise OSError(ctypes.get_errno(), "private mount failed")

    mount(None, b"/", None, (1 << 18) | (1 << 14), None)  # MS_PRIVATE | MS_REC
    for path in (SOCKET.parent.resolve(), BASE):
        mount(b"tmpfs", bytes(path), b"tmpfs", 2 | 4 | 8, b"mode=0700,size=8m")
        if any(path.iterdir()):
            raise RuntimeError("runtime directory not isolated")
    subprocess.run(["ip", "link", "set", "lo", "up"], check=True)
    subprocess.run(["ip", "addr", "add", "192.0.2.1/32", "dev", "lo"], check=True)


def exercise(tmp):
    app = runpy.run_path("tests/compat_support.py")
    pki = runpy.run_path("root/usr/sbin/ike-pki")
    home = tmp / "state"
    pki["handle"](dict(op="init", host="vpn.example.test"), home)
    db = json.loads((home / "state.json").read_text())
    pki["publish"](db)
    cfg = dict(app["EMPTY"], address="192.0.2.1", dns="192.0.2.53",
               host="vpn.example.test", psk=secrets.token_hex(20),
               users={"Lab": dict(password=secrets.token_hex(12), l2tp=True, xauth=True)})
    old = app["EMPTY"]
    for modes in (("v2",), ("v2", "l2tp", "xauth"), ("xauth",), ("l2tp",),
                  ("v2", "xauth"), ("v2", "l2tp"), ("l2tp", "xauth"), ()):
        new = dict(cfg, **{key: True for key in modes})
        app["put"](app["CONF"], app["swan"](new))
        app["reload_services"](new, old)
        pools = app["run"]("swanctl", "--list-pools", "--raw")
        for kind, name in (("v2", "im-v2pool"), ("xauth", "im-xpool")):
            if (name in pools) != bool(new[kind]):
                raise RuntimeError("unexpected address pool " + name)
        print("loaded", ",".join(modes) or "none")
        old = new


def main(exercise=exercise):
    os.umask(0o077)
    isolate()
    for name in ("conf.d", "private", "x509", "x509ca", "x509crl", "rsa",
                 "ecdsa", "pkcs8", "pkcs12", "pubkey", "x509aa", "x509ac", "x509ocsp"):
        (BASE / name).mkdir()
    (BASE / "swanctl.conf").write_text("include conf.d/*.conf\n")
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        config = tmp / "strongswan.conf"
        config.write_text("charon {\n load_modular = yes\n plugins {\n"
                          "  include /etc/strongswan.d/charon/*.conf\n }\n}\n")
        os.environ["STRONGSWAN_CONF"] = str(config)
        daemon = subprocess.Popen(["/usr/lib/ipsec/charon"], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
        try:
            for _ in range(80):
                if daemon.poll() is not None:
                    raise RuntimeError("isolated charon exited")
                if SOCKET.is_socket():
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("isolated socket missing")
            if int(Path("/var/run/charon.pid").read_text()) != daemon.pid:
                raise RuntimeError("unexpected daemon")
            exercise(tmp)
        finally:
            daemon.terminate()
            try:
                daemon.wait(timeout=5)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait()


if __name__ == "__main__":
    main()
