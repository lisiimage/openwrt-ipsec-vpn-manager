"""Offline tests. All secrets generated per run, no router access."""

import copy
import json
import runpy
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

app = runpy.run_path("root/usr/libexec/ike-manager/archive.py")
C = runpy.run_path("tests/compat_support.py", init_globals={"adapter": app["C"]})
P = app["pki"]()


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            P["handle"](dict(op="init", host="vpn.example.test"), home)
            P["handle"](dict(op="issue", name="test", months=12, format="p12"), home)
            row = P["handle"](dict(op="list"), home)["clients"][0]
            P["handle"](dict(op="revoke", name="test", serial=row["serial"]), home)
            cls.db = json.loads((home / "state.json").read_bytes())

    def setUp(self):
        self.c = dict(
            C["EMPTY"],
            v2=True,
            host=self.db["host"],
            address="198.51.100.1",
            dns="192.0.2.1",
            xauth=True,
            l2tp=True,
            psk=secrets.token_hex(24),
            users={
                "test": dict(password=secrets.token_hex(20), l2tp=True, xauth=False),
                "other": dict(password=secrets.token_hex(20), l2tp=False, xauth=True),
                "off": dict(password=secrets.token_hex(20), l2tp=False, xauth=False),
            },
        )

    def test_network_defaults(self):
        lan = dict(interface="lan", up=True, l3_device="br-lan")
        wan = dict(interface="wan", up=True, l3_device="pppoe-wan")
        lan["dns-server"] = ["10.0.0.1"]
        wan["dns-server"] = ["::1", "127.0.0.1", "192.0.2.2"]
        addresses = "1: br-lan: <UP>\n    inet 10.0.0.1/24\n"
        addresses += "2: pppoe-wan@if3: <UP>\n    inet 192.0.2.1/32\n"

        def run(cmd, *args):
            return addresses if cmd == "ip" else json.dumps(dict(interface=[lan, wan]))

        with patch.dict(app["C"], run=run):
            info = app["network_defaults"]()
            self.assertEqual((info["wan"], info["resolver"]), ("pppoe-wan", "192.0.2.2"))
            addresses += "    inet 192.0.2.3/32\n"
            self.assertFalse(app["network_defaults"]()["wan"])
            wan["up"] = False
            self.assertEqual(app["network_defaults"]()["resolver"], "10.0.0.1")

    def test_single_nic(self):
        def run(cmd, *args):
            if cmd == "ip":
                return "1: eth0: <UP>\n    inet 10.0.0.1/24\n"
            return json.dumps(dict(interface=[dict(interface="lan", up=True, l3_device="eth0")]))
        with patch.dict(app["C"], run=run):
            info = app["network_defaults"]()
            self.assertEqual((info["wan"], info["lan"]), ("eth0", "eth0"))

    def test_network_filter(self):
        addresses = ("1: eth0: <BROADCAST,LOWER_UP>\n    inet 192.0.2.50/24\n"
                     "2: wg0: <UP,LOWER_UP>\n    inet 10.0.0.1/24\n"
                     "3: lo: <UP>\n    inet 127.0.0.1/8\n")
        info = C["network_info"]("defaults", addresses, [
            {"interface": "wan", "l3_device": "eth0", "up": False, "dns-server": ["192.0.2.5"]},
            {"interface": "vpn", "l3_device": "wg0", "up": True,
             "dns-server": ["169.254.0.1", "224.0.0.1", "::1", "192.0.2.2"]}])
        self.assertEqual(info["devices"], [dict(device="wg0", names=["vpn"], ips=["10.0.0.1"])])
        self.assertEqual((info["wan"], info["lan"], info["resolver"]), ("", "", "192.0.2.2"))

    def test_network_missing(self):
        with patch.dict(app["C"], run=lambda *args: "{}"):
            self.assertEqual(app["network_defaults"](), dict(devices=[], wan="", lan="", resolver=""))
        for line in ("", "inet 0.0.0.0/24", "inet 127.0.0.1/8", "inet 999.0.0.1/24"):
            self.assertIsNone(C["network_info"]("resolve", line)["address"])

    def test_access_rules(self):
        for lan in ("wan0", "lan0"):
            for internet in (True, False):
                for home in (True, False):
                    policy = dict(internet=internet, home=home, lan=lan)
                    cfg = dict(self.c, out="wan0", access=policy)
                    rules = C["firewall"](cfg)
                    self.assertEqual(app["public"](cfg)["access"], policy)
                    for pool in (cfg["lpool"], cfg["xpool"], cfg["pool"]):
                        for chain in ("forward", "srcnat"):
                            lines = [line for line in rules[chain].splitlines() if pool in line]
                            self.assertEqual(any('oifname "wan0" ip daddr != ' in v for v in lines), internet)
                            self.assertEqual(any(f'oifname "{lan}" ip daddr {{ ' in v for v in lines), home)
                            self.assertEqual(any("th dport 53" in v for v in lines), internet)
                            if chain == "forward":
                                self.assertTrue(lines[-1].endswith("counter drop"))
                        local = [line for line in rules["input"].splitlines() if pool in line]
                        self.assertEqual(any(v.endswith("counter accept") and "dport" not in v for v in local), home)
                        self.assertTrue(local[-1].endswith("counter drop"))

    def test_legacy_access(self):
        cfg = dict(self.c, out="old0")
        restored = app["decrypt"](*app["encrypt"](self.db, cfg))[1]
        self.assertIsNone(app["public"](restored)["access"])
        self.assertIn('oifname "old0" counter accept', C["firewall"](restored)["forward"])
        self.assertNotIn("ip daddr !=", C["firewall"](restored)["forward"])

    def test_roundtrip(self):
        self.c.update(out="wan0", access=dict(internet=False, home=True, lan="br-lan"))
        blob, key = app["encrypt"](self.db, self.c)
        for value in [
            self.c["psk"],
            self.c["users"]["test"]["password"],
            self.db["ca"]["key"],
        ]:
            self.assertNotIn(value.encode(), blob)
        self.assertEqual(app["decrypt"](blob, key), (self.db, self.c))
        self.assertNotIn("psk", app["public"](self.c))
        self.assertNotIn("users", app["public"](self.c))
        with self.assertRaises(C["Problem"]):
            app["decrypt"](blob[:-1] + bytes([blob[-1] ^ 1]), key)
        with self.assertRaises(C["Problem"]):
            app["decrypt"](blob, "wrong")

    def test_no_pki(self):
        self.c["v2"] = False
        self.assertEqual(app["decrypt"](*app["encrypt"](None, self.c)), (None, self.c))

    def test_stale_preview(self):
        blob, key = app["encrypt"](self.db, self.c)
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            with patch.dict(
                app["restore_data"].__globals__,
                STATE=state,
                CONFIG=Path(tmp) / "config",
                # Validate against the fixture's CRL directory, never the host CA.
                pki=lambda: dict(P, check_version=lambda db: P["check_version"](db, Path(tmp))),
                check_config=lambda c, db: None,
                activate=lambda db, c: self.fail("unexpected write"),
            ):
                with self.assertRaises(C["Problem"]):
                    app["restore_data"](blob, key, "bad")
                self.assertFalse(state.exists())
                state.touch()
                with self.assertRaises(C["Problem"]):
                    app["restore_data"](blob, key)

    def test_pppoe(self):
        addresses = "    inet 198.51.100.1 peer 192.0.2.99/32 scope global pppoe-wan"
        c = dict(self.c, listen="pppoe-wan")
        def run(*args):
            return addresses if "addr" in args else ""
        with patch.dict(C["resolve"].__globals__, run=run), patch.object(Path, "is_dir", return_value=True):
            C["resolve"](c)
            self.assertEqual(c["address"], "198.51.100.1")
            C["validate"](c)
            addresses = addresses.replace("100.1 ", "100.2 ")
            C["resolve"](c)
            self.assertEqual(c["address"], "198.51.100.2")
            addresses += "\n    inet 192.0.2.10/24"
            with self.assertRaises(C["Problem"]):
                C["resolve"](c)

    def test_rebind_transaction(self):
        cfg = dict(self.c, listen="pppoe-wan")
        address = cfg["address"]
        calls = []

        def run(*args):
            if "addr" in args:
                return f"    inet {address} peer 192.0.2.99/32 scope global pppoe-wan"
            return ""

        def deploy(new, old):
            calls.append((new["address"], old["address"]))
            if new["address"] == "198.51.100.3":
                raise C["Problem"]("reload failed")

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            state = root / "compat.json"
            state.write_text(json.dumps(cfg))
            with patch.dict(C["resolve"].__globals__, run=run), patch.dict(C["main"].__globals__, HOME=root, RUN=root, STATE=state,
                            run=run, deploy=deploy), patch.object(Path, "is_dir", return_value=True):
                C["main"]("rebind", {})
                self.assertFalse(calls)
                address = "198.51.100.2"
                C["main"]("rebind", {})
                C["main"]("rebind", {})
                self.assertEqual(calls, [(address, cfg["address"])])
                self.assertEqual(json.loads(state.read_text())["address"], address)
                saved = state.read_bytes()
                address = "198.51.100.3"
                with self.assertRaisesRegex(C["Problem"], "reload failed"):
                    C["main"]("rebind", {})
                self.assertEqual(calls[-2:], [(address, "198.51.100.2"), ("198.51.100.2", address)])
                self.assertEqual(state.read_bytes(), saved)

    def test_advanced(self):
        p = dict(first="10.218.12.9", last="10.218.12.22", proxy=True, restrict=True,
                 legacy=True, mss=1280, extra="192.0.2.2", dnsTargets="8.8.8.8",
                 dnsPort=6353, tcpPort=6351, udpPort=6352, mark=123)
        c = dict(self.c, profile=p, out="wan0", access=dict(internet=True, home=True, lan="lan0"))
        config = C["swan"](c)
        for line in ("10.218.12.9-10.218.12.22", "198.51.100.1,192.0.2.2", "mobike = no",
                     "encap = yes", "life_time = 24h", "revocation = strict"):
            self.assertIn(line, config)
        rules = C["firewall"](c)
        self.assertIn("redirect to :6353", rules["dstnat"])
        self.assertIn("meta mark 123", rules["input"])
        self.assertIn("6351", rules["input"])
        self.assertNotIn("reqid 27103 counter accept", rules["input"])
        self.assertIn("set 1280", rules["mangle_prerouting"])
        self.assertTrue(C["must_disconnect"](c, self.c, "v2"))
        blob, key = app["encrypt"](self.db, c)
        self.assertEqual(app["decrypt"](blob, key), (self.db, c))
        self.assertFalse(app["public"](self.c)["profile"]["proxy"])
        self.assertFalse(C["firewall"](self.c)["dstnat"])
        self.assertFalse(C["firewall"](dict(c, v2=False))["mangle_prerouting"])

    def test_invalid_profile(self):
        for changes in (dict(first="10.218.12.1"), dict(first="10.218.12.3", last="10.218.12.1"),
                        dict(first="10.218.12.0", last="10.218.12.255"),
                        dict(first="10.218.12.1", last="10.218.13.1"),
                        dict(legacy=1), dict(dnsTargets="10.0.0.1;drop"), dict(mark=-1),
                        dict(mss=1500), dict(extra="foo"), dict(proxy=True), dict(udpPort=5333),
                        dict(unknown=True), dict(tcpPort=4500)):
            with self.subTest(changes=changes), self.assertRaises(C["Problem"]):
                C["profile"](dict(self.c, profile=changes))

    def test_mixed_profiles(self):
        conf = C["swan"](self.c)
        for name in (
            "im-v2",
            "im-l2tp",
            "im-xauth",
            "im-v2pool",
            "im-xpool",
            "revocation = strict",
            "send_cert = always",
        ):
            self.assertIn(name, conf)
        self.assertNotIn(self.c["users"]["off"]["password"].encode().hex(), conf)
        c = copy.deepcopy(self.c)
        c.update(xauth=False, l2tp=False)
        self.assertNotIn("secrets", C["swan"](c))
        self.assertIn("27103", C["firewall"](c)["input"])


if __name__ == "__main__":
    unittest.main()
