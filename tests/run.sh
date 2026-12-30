#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 tests/pki.py
python3 tests/compat.py
python3 tests/setup.py
python3 tests/sessions.py
python3 tests/parse_sa.py
python3 tests/ppp.py
python3 tests/firewall.py
python3 tests/rollback.py
python3 tests/config.py
python3 tests/reload.py
python3 tests/validation.py
python3 tests/lifecycle.py
python3 tests/rpc.py
if [ "${WIZARD_AS_ROOT:-0}" = 1 ]; then
    sudo env TEST_NATIVE_ARCHIVE=1 "$(command -v python3)" tests/wizard.py
else
    python3 tests/wizard.py
fi
