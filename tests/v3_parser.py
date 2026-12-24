"""Frozen v3.4.0-r1 reference for synthetic SA comparisons only."""
import re

PROFILES = {"v2": ("im-net", 27103), "xauth": ("im-xauth", 27102), "l2tp": ("im-l2tp", 27101)}


def ppp_rows(peers):
    return []


def parse(raw, group):
    peers = set()
    rows = []
    for block in re.split(r"(?=^[^\s])", raw, flags=re.M):
        m = re.match(r"im-(v2|xauth|l2tp): #(\d+), ESTABLISHED, IKEv[12], ([0-9a-f]+)_i", block)
        if not m:
            continue
        kind, ident, spi = m.groups()
        if (kind == "v2") != (group == "v2"):
            continue
        child, reqid = PROFILES[kind]
        parts = re.split(r"^  [^\s]+: #\d+, ", block, flags=re.M)
        header = parts[0]
        installed = [p for p in parts[1:] if p.startswith(f"reqid {reqid}, INSTALLED,")]
        if not installed or not re.search(rf"^  {child}: #\d+, reqid {reqid}, INSTALLED,", block, re.M):
            continue
        remote = re.search(r"^  remote '([^']*)' @ ([0-9.]+)\[\d+\](.*)$", header, re.M)
        age = re.search(r"^  established (\d+)s ago", header, re.M)
        if not remote or not age:
            continue
        name, peer, extra = remote.groups()
        if kind == "l2tp":
            peers.add(peer)
            continue
        vip = re.search(r"\[([0-9.]+)\]$", extra)
        if kind == "xauth":
            user = re.search(r"XAuth: '([^']+)'", extra)
            if not user:
                continue
            name = user[1]
        if not vip:
            continue
        def total(direction):
            return sum(int(v) for part in installed for v in re.findall(
                rf"^    {direction}\s+\w+,\s*(\d+) bytes", part, re.M))
        # An IKE_AUTH response can be rejected by the client even though
        # charon has already installed the CHILD_SA. Await traffic or the first DPD.
        rx = total("in")
        pending = kind == "v2" and not rx and int(age[1]) < 12
        pending = pending or bool(re.search(r"^  active: .*DPD", header, re.M))
        rows.append(dict(kind=kind, token=f"i-{ident}-{spi}", name=name, peer=peer,
                         ip=vip[1], age=int(age[1]), rx=rx, tx=total("out"),
                         pending=pending))
    if peers:
        rows.extend(ppp_rows(peers))
    return rows
