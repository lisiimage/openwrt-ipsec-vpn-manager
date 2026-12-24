"""Temporary pidfd helper for noarch packages without the native executable."""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

if len(sys.argv) != 2 or not re.fullmatch(r"p-[0-9]+-[0-9]+", sys.argv[1]):
    sys.exit(2)
pid = int(sys.argv[1].split("-")[1])
if pid <= 1:
    sys.exit(2)
fd = os.pidfd_open(pid)
try:
    subprocess.run([Path(__file__).with_name("sessions"), "verify-ppp", sys.argv[1]],
                   check=True, timeout=5)
    signal.pidfd_send_signal(fd, signal.SIGTERM)
finally:
    os.close(fd)
