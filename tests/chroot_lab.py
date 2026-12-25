"""Run packaged RPCs without Python in a minimal userspace, against private charon."""
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import charon_lab


def exercise(tmp):
    jail = tmp / "jail"
    dest = lambda path: jail / str(path).lstrip("/")
    for name in ("etc/swanctl", "var/run", "dev", "tmp", "proc", "bin", "usr/bin", "usr/sbin", "usr/lib"):
        (jail / name).mkdir(parents=True, exist_ok=True)
    for path in Path("dist").glob("*-4.0.0_pre4-r1.apk"):
        subprocess.run(["apk", "extract", "--allow-untrusted", path.resolve()], cwd=jail, check=True)
    for name in ("/bin/busybox", "/usr/bin/ucode", "/usr/bin/jsonfilter", "/usr/sbin/swanctl"):
        shutil.copy(name, dest(name))
    for name in ("/bin/sh", "/bin/sync", "/usr/bin/sha256sum", "/usr/bin/logger"):
        dest(name).symlink_to("/bin/busybox")
    for name in ("/usr/lib/ipsec", "/usr/lib/ucode", "/etc/strongswan.d"):
        shutil.copytree(name, dest(name), symlinks=True)
    for folder in (Path("/lib"), Path("/usr/lib")):
        for path in folder.glob("*.so*"):
            if path.is_file() and "python" not in path.name:
                dest(path).parent.mkdir(exist_ok=True)
                shutil.copy(path, dest(path), follow_symlinks=False)
    for f in Path("/etc").glob("ld-musl*.path"):
        shutil.copy(f, dest(f))
    if any(jail.rglob("*python*")) or any(jail.rglob("*.py")):
        raise RuntimeError("unexpected Python files in jail")
    shutil.copy(os.environ["STRONGSWAN_CONF"], dest("/etc/strongswan.conf"))
    env = dict(PATH="/usr/sbin:/usr/bin:/sbin:/bin", STRONGSWAN_CONF="/etc/strongswan.conf")
    libc = ctypes.CDLL(None, use_errno=True)
    mounted = []

    def rpc(op, **params):
        response = subprocess.run(["/usr/sbin/chroot", jail, "/usr/libexec/rpcd/ike.manager", "call", op],
                                  env=env, input=json.dumps(params), capture_output=True, text=True,
                                  check=True, timeout=40)
        result = json.loads(response.stdout)
        if "error" in result:
            raise RuntimeError((op, result["error"]))
        return result

    try:
        for path in ("/dev/null", "/dev/urandom", "/dev/random", "/proc", "/var/run", "/etc/swanctl"):
            target = dest(path)
            if not target.exists():
                target.touch()
            if libc.mount(os.fsencode(path), bytes(target), None, ctypes.c_ulong(4096), None):
                raise OSError(ctypes.get_errno(), "private bind mount")
            mounted.append(target)
        if not rpc("init", host="vpn.example.test")["loaded"]:
            raise RuntimeError("CA not loaded")
        rpc("issue", name="Phone", months=6, format="mobileconfig")
        item = rpc("list")["clients"][0]
        rpc("export", name="Phone", serial=item["serial"], format="sswan")
        rpc("renew", name="Phone", serial=item["serial"], months=3, format="p12")
        item = rpc("list")["clients"][0]
        rpc("revoke", name="Phone", serial=item["serial"])
        if not rpc("list")["clients"][0]["revoked"] or not rpc("refresh")["loaded"]:
            raise RuntimeError("revocation not published")
        if not rpc("backup")["archive"]:
            raise RuntimeError("backup failed")
        print("PASS: packaged RPCs in Python-free chroot with private charon")
    finally:
        for target in reversed(mounted):
            if libc.umount2(bytes(target), 2):
                raise OSError(ctypes.get_errno(), "cannot detach lab mount")


if __name__ == "__main__":
    charon_lab.main(exercise)
