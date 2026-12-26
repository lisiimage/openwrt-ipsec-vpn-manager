"""Run packaged RPCs without Python in a minimal userspace, against private charon."""
import base64
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import charon_lab


def exercise(tmp):
    jail = tmp / "jail"
    dest = lambda path: jail / str(path).lstrip("/")
    for name in ("etc/swanctl", "etc/config", "sbin", "var/run", "dev", "tmp", "proc", "bin", "usr/bin", "usr/sbin", "usr/lib"):
        (jail / name).mkdir(parents=True, exist_ok=True)
    for path in Path(os.environ.get("OUT_DIR", "dist/4.0.0")).glob("*-4.0.0-r1.apk"):
        subprocess.run(["apk", "extract", "--allow-untrusted", path.resolve()], cwd=jail, check=True)
    keep = dest("/lib/upgrade/keep.d/ike-manager").read_text().splitlines()
    if set(keep) != {"/etc/ike-manager/state.json", "/etc/ike-manager/compat.json"}:
        raise RuntimeError("unexpected sysupgrade state file list")
    for name in ("/bin/busybox", "/sbin/ubusd", "/sbin/rpcd", "/bin/ubus", "/usr/bin/ucode", "/usr/bin/jsonfilter", "/usr/sbin/swanctl"):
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

    dest("/etc/passwd").write_text("root:x:0:0:root:/root:/bin/sh\n")
    dest("/etc/group").write_text("root:x:0:\n")
    services = []
    prefix = ["/usr/sbin/chroot", jail]

    def bus(*args):
        return subprocess.run(prefix + ["/bin/ubus", "-s", "/tmp/lab.sock", "-t", "45", *args], env=env,
                              capture_output=True, text=True, timeout=50)

    def rpc(op, **params):
        response = bus("call", "ike.manager", op, json.dumps(params))
        if response.returncode:
            raise RuntimeError((op, response.returncode, response.stderr[:160]))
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
        # /var/run is the empty mount created by charon_lab, never the router bus.
        dest("/var/run/ubus").mkdir(exist_ok=True)
        for name in ("ubusd", "rpcd"):
            proc = subprocess.Popen(prefix + ["/sbin/" + name, "-s", "/tmp/lab.sock"], env=env, stdout=subprocess.DEVNULL,
                                    stderr=None)
            services.append(proc)
            for _ in range(60):
                if proc.poll() is not None:
                    raise RuntimeError(name + " exited")
                result = bus("list")
                if result.returncode == 0 and (name == "ubusd" or
                    {"ike.manager", "ike.setup", "ike.compat"} <= set(result.stdout.splitlines())):
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError((name, "failed to register", dest("/tmp/lab.sock").is_socket(), result.stdout, result.stderr))
        if rpc("list") != {"initialized": False, "clients": []}:
            raise RuntimeError("unexpected initial inventory")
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
        backup = json.loads(bus("call", "ike.setup", "backup", "{}").stdout)
        size = 0
        while size < backup["size"]:
            request = json.dumps(dict(token=backup["token"], offset=size))
            reply = json.loads(bus("call", "ike.setup", "read", request).stdout)
            chunk = base64.b64decode(reply["data"], validate=True)
            if not chunk:
                raise RuntimeError("empty transfer chunk")
            size += len(chunk)
        if size != backup["size"]:
            raise RuntimeError("truncated backup")
        reply = bus("call", "ike.setup", "discard", json.dumps(dict(token=backup["token"])))
        if not json.loads(reply.stdout)["ok"]:
            raise RuntimeError("transfer cleanup failed")
        for obj in ("ike.compat", "ike.setup", "ike.manager"):
            if "status" not in bus("-v", "list", obj).stdout:
                raise RuntimeError(obj + " missing status method")
        print("PASS: packaged RPCs through private ubusd, rpcd and charon in Python-free chroot")
    finally:
        for proc in reversed(services):
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for target in reversed(mounted):
            if libc.umount2(bytes(target), 2):
                raise OSError(ctypes.get_errno(), "cannot detach lab mount")


if __name__ == "__main__":
    charon_lab.main(exercise)
