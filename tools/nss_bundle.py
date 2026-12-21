"""Read an offline SQL NSS copy and a separately supplied signed CRL."""

import argparse
import json
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.serialization import pkcs12


def convert(directory, host, crl, ca_name, pin, public):
    db = "sql:" + str(directory.resolve())

    def run(*args):
        return subprocess.run(
            [*args, "-d", db],
            check=True,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "LC_ALL": "C"},
        ).stdout

    names = []
    for line in run("certutil", "-L").decode().splitlines():
        if not line.strip() or "Certificate Nickname" in line or "SSL,S/MIME" in line:
            continue
        match = re.fullmatch(r"(.+?)\s+([a-zA-Z]*,[a-zA-Z]*,[a-zA-Z]*)\s*", line)
        if not match or match[1] in names:
            raise ValueError("NSS 清单不明确")
        names.append(match[1])
    if not {ca_name, host} <= set(names) or not set(public) <= set(names) - {
        ca_name,
        host,
    }:
        raise ValueError("核对 NSS 昵称清单")
    raw = crl.read_bytes()
    parsed = (
        x509.load_pem_x509_crl if raw.startswith(b"-----") else x509.load_der_x509_crl
    )(raw)
    out = dict(
        host=host, clients={}, crl=parsed.public_bytes(ser.Encoding.PEM).decode()
    )
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        password = secrets.token_urlsafe(32).encode()
        (d / "pw").write_bytes(password + b"\n")
        (d / "empty").write_bytes(b"\n")
        for name in names:
            cert = x509.load_der_x509_certificate(
                run("certutil", "-L", "-n", name, "-r")
            )
            row = {"cert": cert.public_bytes(ser.Encoding.PEM).decode()}
            if name not in public:
                f = d / "one.p12"
                run(
                    "pk12util",
                    "-o",
                    str(f),
                    "-n",
                    name,
                    "-k",
                    str(pin or d / "empty"),
                    "-w",
                    str(d / "pw"),
                )
                k, c, _ = pkcs12.load_key_and_certificates(f.read_bytes(), password)
                f.unlink()
                if not k or cert != c:
                    raise ValueError("密钥导出失败")
                row["key"] = k.private_bytes(
                    ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()
                ).decode()
            if name == ca_name:
                out["ca"] = row
            elif name == host:
                out["server"] = row
            else:
                out["clients"][name] = row
    return out


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("host")
    parser.add_argument("crl", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ca", default="IKEv2 VPN CA")
    parser.add_argument("--pin-file", type=Path)
    parser.add_argument("--public-only", action="append", default=[])
    a = parser.parse_args()
    bundle = convert(a.directory, a.host, a.crl, a.ca, a.pin_file, a.public_only)
    with a.output.open("x") as f:
        json.dump(bundle, f)
