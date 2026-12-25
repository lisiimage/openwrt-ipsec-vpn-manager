"""Optional native test. Build the test helper with SESSION_VERIFIER="./sessions"."""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from ppp import SRC, TRANSPORT


class NativePPP(unittest.TestCase):
    def test_pin_and_recheck(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        lab = Path(tmp.name)
        for name in ("sessions", "swanctl.uc", "sa.uc", "parse-sa.uc", "ppp-up.uc"):
            shutil.copy(SRC / name, lab / name)
        helper = lab / "ppp-disconnect"
        shutil.copy("dist/test-ppp-disconnect", helper)
        module = (SRC / "ppp.uc").read_text()
        for original, target in [("/sys/class/net", "net"), ("/var/run/ike-compat", "run")]:
            module = module.replace("'" + original + "'", repr(str(lab / target)))
        (lab / "ppp.uc").write_text(module)
        run = lab / "run"
        run.mkdir()
        (run / "pid").write_text(str(os.getpid()))
        shutil.copy(sys.executable, lab / "pppd")
        (lab / "swanctl").write_text("#!/bin/sh\n[ \"$1\" = --list-sas ] || exit 2\ncat transport\n")
        (lab / "swanctl").chmod(0o700)
        (lab / "transport").write_text(TRANSPORT)
        (lab / "cat").symlink_to(shutil.which("cat"))
        (lab / "ucode").symlink_to(shutil.which("ucode"))
        env = dict(os.environ, PATH=str(lab), PEERNAME="Alice")

        def invoke(*args):
            return subprocess.run(args, env=env, cwd=lab, timeout=6, capture_output=True)

        def session(iface):
            net = lab / "net" / iface
            (net / "statistics").mkdir(parents=True)
            (net / "flags").write_text("0x1")
            for direction in ("rx", "tx"):
                (net / "statistics" / (direction + "_bytes")).write_text("42")
            child = subprocess.Popen([lab / "pppd", "-c",
                                      "import time; print('ready',flush=True); time.sleep(30)",
                                      "pppol2tp_lns_mode", run / "options"], stdout=subprocess.PIPE)
            self.addCleanup(child.stdout.close)
            self.addCleanup(child.wait, 5)
            self.addCleanup(child.terminate)
            self.assertEqual(child.stdout.readline(), b"ready\n")
            env["PPPD_PID"] = str(child.pid)
            result = invoke(lab / "ppp-up.uc", iface, "tty", "0", "10.218.10.1",
                            "10.218.10.2", "192.0.2.2")
            self.assertEqual(result.returncode, 0, result.stderr)
            state = json.loads((run / (iface + ".json")).read_text())
            return child, f'p-{child.pid}-{state["start"]}'

        first, token = session("ppp1")
        other, second = session("ppp2")
        for bad in ("p-1-1", token + "0", "p-0-1", "p-+2-1", "p-2147483648-1"):
            self.assertNotEqual(invoke(helper, bad).returncode, 0)
        (lab / "transport").write_text("")
        self.assertNotEqual(invoke(helper, token).returncode, 0)
        self.assertIsNone(first.poll())
        (lab / "transport").write_text(TRANSPORT)
        result = invoke(lab / "sessions", "compat", token)
        self.assertEqual(json.loads(result.stdout), {"ok": True}, result.stderr)
        self.assertEqual(first.wait(3), -signal.SIGTERM)
        self.assertIsNone(other.poll())
        self.assertEqual(json.loads(invoke(lab / "sessions", "compat").stdout)["rows"][0]["token"], second)

        # An installed but broken native binary must never trigger fallback.
        shutil.copy(SRC / "ppp-fallback.py", lab / "ppp-fallback.py")
        helper.chmod(0o600)
        self.assertIn("error", json.loads(invoke(lab / "sessions", "compat", second).stdout))
        self.assertIsNone(other.poll())
        helper.unlink()
        # A missing core is an incomplete v4 installation. Do not signal by PID.
        self.assertIn("error", json.loads(invoke(lab / "sessions", "compat", second).stdout))
        self.assertIsNone(other.poll())
        shutil.copy("dist/test-ppp-disconnect", helper)
        result = invoke(lab / "sessions", "compat", second)
        self.assertEqual(json.loads(result.stdout), {"ok": True}, result.stderr)
        self.assertEqual(other.wait(3), -signal.SIGTERM)


if __name__ == "__main__":
    unittest.main()
