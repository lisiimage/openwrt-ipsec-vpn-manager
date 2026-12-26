"""Offline validation contract. Run Validation.test_matrix against v3 as well."""
import json
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import patch

helper = Path("root/usr/libexec/ike-manager/compat.py")
app = runpy.run_path("tests/compat_support.py" if helper.exists() else "root/usr/libexec/rpcd/ike.compat")
USER = dict(password="S" * 12, xauth=True, l2tp=True)
CFG = dict(app["EMPTY"], l2tp=True, xauth=True, v2=True, host="vpn.example.test",
           address="192.0.2.1", dns="192.0.2.53", out="wan0", users={"Demo": USER},
           access=dict(home=True, internet=True, lan="lan0"), psk="K" * 24)
PROXY = dict(dnsPort=5333, tcpPort=5331, udpPort=5332, mark=101)


def matrix():
    yield True, {}, {}
    for key, good, bad in [
        ("lpool", ["172.16.0.0/24", "172.31.255.0/24", "192.168.0.0/24", "10.0.0.0/24",
                   "10.1.1.0/255.255.255.0", "10.1.2.0/0.0.0.255"],
         ["172.15.255.0/24", "172.32.0.0/24", "192.169.0.0/24", "10.2.3.1/24",
          "10.0.0.0/23", "10.218.11.0/24", "10.218.12.0/24"]),
        ("dns", ["192.0.2.1", "10.1.1.1"], ["127.0.0.1", "0.0.0.0", "224.0.0.1",
         "240.0.0.1", "255.255.255.255", "1.2.3.04", "1.2.3.256", "::1"]),
        ("host", ["198.51.100.1", "a" * 63 + ".test"], ["a" * 64, "-vpn", "a..b", "a b"]),
        ("psk", ["z" * 24, "z" * 96], ["z" * 23, "z" * 97, "z" * 24 + "\n"]),
        ("out", ["wan0"], ["", "lo", "../", "x" * 16]),
        ("address", ["192.0.2.1"], ["192.0.2.2"]),
        ("v2", [False], [1, "yes"]),
    ]:
        for valid, values in [(True, good), (False, bad)]:
            for value in values:
                yield valid, {key: value}, {}
    for n in (0, 1, 128, 129):
        yield 1 <= n <= 128, dict(users={f"u{i}": USER for i in range(n)}), {}
    for n in (11, 12, 96, 97):
        yield 12 <= n <= 96, dict(users={"Demo": dict(USER, password="x" * n)}), {}
    for n in (0, 1, 40, 41):
        yield 1 <= n <= 40, dict(users={"a" * n: USER}), {}
    for flag in ("xauth", "l2tp"):
        for value in (False, 1):
            yield False, dict(users={"Demo": dict(USER, **{flag: value})}), {}
    for route, ok in [("default via 192.0.2.1", True), ("10.0.0.0/8 dev lan", False),
                      ("10.218.10.128/25 dev wan", False), ("10.218.9.0/24 dev lan", True),
                      ("10.218.12.255/32 dev lan", False), ("10.218.13.0/24 dev lan", True)]:
        yield ok, {}, dict(route=route)
    for name, base, size, ok in [("other", "10.218.9.255", 1, True),
                                  ("other", "10.218.9.255", 2, False),
                                  ("other", "10.218.12.255", 1, False),
                                  ("im-v2pool", "10.218.12.1", 254, True),
                                  ("im-xpool", "10.218.11.1", 254, True)]:
        yield ok, {}, dict(pools=f"get-pools reply {{{name} {{base={base} size={size} online=0}}}}")
    for key, good, bad in [
        ("mark", [1, 4294967295], [0, 4294967296, True]),
        ("mss", [0, 536, 1460], [535, 1461, 1200.5]),
        ("tcpPort", [1024, 65535], [1023, 65536, 5333, 5332, 1701, 4500]),
        ("dnsTargets", ["", "192.0.2.2 " * 8], ["192.0.2.2 " * 9, "127.0.0.1"]),
        ("extra", ["192.0.2.1"], ["192.0.2.9"]),
    ]:
        for valid, values in [(True, good), (False, bad)]:
            for value in values:
                yield valid, dict(profile={key: value}), {}
    for detected, ok in [(PROXY, True), ({}, False), (dict(PROXY, mark=9), False)]:
        yield ok, dict(profile=dict(proxy=True)), dict(proxy=detected)
    for first, last, ok in [(1, 254, True), (1, 1, True), (0, 3, False), (1, 255, False), (5, 4, False)]:
        yield ok, dict(profile=dict(first=f"10.218.12.{first}", last=f"10.218.12.{last}")), {}


def check(cfg, route="", pools="", proxy=None):
    def run(*args):
        if "addr" in args:
            return "inet 192.0.2.1 peer 192.0.2.254/32"
        if "route" in args:
            return route
        if "--list-pools" in args:
            return pools
        raise AssertionError(args)
    with patch.dict(app["validate"].__globals__, run=run, detected_proxy=lambda: proxy), \
            patch.object(Path, "is_dir", return_value=True):
        app["validate"](cfg)


class Validation(unittest.TestCase):
    def test_matrix(self):
        for i, (ok, changes, facts) in enumerate(matrix()):
            with self.subTest(case=i, fields=list(changes)):
                try:
                    check(dict(CFG, **changes), **facts)
                except app["Problem"] as error:
                    self.assertFalse(ok, str(error))
                else:
                    self.assertTrue(ok)

    def test_invalid_snapshot(self):
        for pools in ("wrong {base=10.218.9.0 size=1} other {base=10.218.11.1 size=1}",
                      "im-v2pool {base=10.218.12.1 size=254} other {base=10.218.10.0 size=20}"):
            with self.assertRaisesRegex(app["Problem"], "IPsec"):
                check(CFG, pools=pools)
        with self.assertRaises(app["Problem"]):
            check(CFG, route="192.0.2.0/34 dev wan")
        with self.assertRaises(app["Problem"]):
            check(dict(CFG, profile=dict(proxy=True)), proxy={"mark": 101})

    def test_private_input(self):
        with patch.object(subprocess, "run", wraps=subprocess.run) as run:
            check(CFG)
            self.assertNotIn(CFG["psk"], str(run.call_args.args))
            self.assertNotIn(USER["password"], str(run.call_args.args))
            app["profile"](CFG)
            data = json.loads(run.call_args.kwargs["input"])["config"]
            self.assertNotIn("users", data)
            self.assertNotIn("psk", data)


if __name__ == "__main__":
    unittest.main()
