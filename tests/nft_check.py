"""Optional OpenWrt-only kernel validation. Never install a ruleset."""
import os
import subprocess
from firewall import app, cases

CHAINS = {
    "input": "filter hook input priority filter",
    "output": "filter hook output priority filter",
    "forward": "filter hook forward priority filter",
    "srcnat": "nat hook postrouting priority srcnat",
    "dstnat": "nat hook prerouting priority dstnat",
    "mangle_prerouting": "filter hook prerouting priority mangle",
}


def check():
    for count, cfg in enumerate(cases(), 1):
        rules = app["firewall"](cfg)
        script = "table inet ike_test_%d {\n" % os.getpid()
        for name, hook in CHAINS.items():
            script += "chain %s { type %s; policy accept;\n%s}\n" % (name, hook, rules[name])
        subprocess.run(["nft", "-c", "-f", "-"], input=script + "}\n",
                       text=True, check=True, timeout=5)
    print(f"nft check passed: {count} configurations")


if __name__ == "__main__":
    check()
