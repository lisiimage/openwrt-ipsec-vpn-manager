# v4 development checks

The development branch is based on 3.4.0-r1. Keep the installed release unchanged
while running these checks from a separate checkout on an OpenWrt test guest.
Run `sh tests/run.sh` with ucode, Python 3.11+ and cryptography 46 installed.
Run `python3 tests/baseline.py` for a synthetic CA, two clients, one revocation
and an encrypted backup round trip. It prints measurements only. Never commit
keys, profiles, live session dumps or backup files.

## Reference measurements

One x86_64 OpenWrt 25.12.7 run with Python cryptography 46.0.6:

| Measurement | v3.4.0-r1 |
| --- | ---: |
| Installed package reported by apk, excluding dependencies | 119 KiB |
| Python baseline process peak RSS | 24,972 KiB |
| Initialize test identity | 1,306 ms |
| Issue PKCS#12, two samples | 425 / 529 ms |
| Mean local ike.manager status RPC, five calls | 107 ms |

These samples exclude browser rendering. Measure clean firmware storage deltas
and full page timings separately before making performance claims.

## Session boundary

The manager calls sessions v2 and the compatibility RPC calls sessions compat.
An optional second argument identifies a single live session to disconnect.
Listing returns a JSON object with rows. Failure returns an error, never an
empty success. Disconnect returns ok or error. Never infer identity from a name.
The ucode PPP hook writes private runtime files atomically. Older pppd
configurations may still invoke sessions, which forwards the callback.
The ucode controller runs swanctl with a four-second listing timeout and
a private anonymous output file. The shared sa.uc module parses at most
4 MiB per response. Disconnect requires a current inventory match and
confirmation that the same token has disappeared. A failed query returns
an error. The controller uses ppp-disconnect when installed alongside sessions. It pins
the PID with pidfd_open before calling the fixed sessions verify-ppp entry point
and only signals the pinned process after a successful live inventory check.
Failure never falls back to a numeric PID signal. Transitional noarch builds
without the helper retain Python pidfd handling.

Build the production helper with `make -C src CC="$TARGET_CC"` on a Linux
toolchain with pidfd syscall definitions. Do not put target binaries in the
noarch package. SDK packaging is still pending.

For the optional disposable Linux guest test, compile a test binary with the
guest toolchain and copy it to the test checkout under dist:

```sh
mkdir -p dist
cc -Os -Wall -Wextra -Werror -DSESSION_VERIFIER='"./sessions"' \
    src/ppp-disconnect.c -o dist/test-ppp-disconnect
python3 tests/native_ppp.py
```

The relative verifier is for the temporary test directory only. Never install
the test binary. The test uses disposable child processes and synthetic SAs.

The offline parser entry point parse-sa.uc accepts v2 or compat and reads at most 4 MiB of swanctl output
plus one byte to detect overflow. It emits rows and distinct L2TP peer addresses.
An IPsec transport alone does not establish that a PPP user is online.
The test-only Python reference preserves v3 parser behavior on synthetic inputs.
Only the expected child name and reqid contribute to the new counters.

## Firewall validation

The Python controller passes validated network fields to firewall.uc before
stopping services or writing files. The response must include exactly six chains.
tests/firewall.py compares the ordered rules against a v3.4.0-r1 digest over
136 synthetic configurations. On a test OpenWrt guest, run
`python3 tests/nft_check.py` for additional nft check-only validation.
Run `python3 tests/netns.py` separately as root in a disposable Linux guest
with network namespace support, Python os.setns, ip-full, nft and ping.
It creates isolated router, client and server namespaces and substitutes a
test table for the system fw4 backend. It checks router, LAN and simulated
Internet reachability for four policies and again after a post-commit error.
This exercises real nftables forwarding and recovery. A live fw4 service
reload and real tunneled traffic remain separate integration checks.

## Service configuration and reload

The compatibility controller validates inputs and supplies only the active
accounts to config.uc through stdin. The renderer returns the strongSwan,
LNS and PPP files through stdout. Deployment checks the complete file set
before stopping the LNS or overwriting any configuration.

reload.uc receives only the enabled and disconnect flags for each protocol.
It reloads credentials, pools and connections, verifies the expected profiles
and checks affected SAs after termination. A profile-wide disconnect still
affects all sessions on that profile, as in v3. Individual user-initiated
disconnects use the separate session token path.

The default suite includes a v3 digest over 64 synthetic configurations,
a 128-account case and isolated swanctl command tests. The digest normalizes
the PPP hook path. To reproduce it against the original v3 checkout, run the
v4 tests/config.py file with argument Config.test_v3_parity from that checkout.

For an optional live parser and reload test, run `python3 tests/charon_lab.py`
as root in a disposable OpenWrt guest. It requires Linux network and mount
namespaces, Python ctypes and the OpenWrt strongSwan installation layout.
It starts a separate charon with private runtime and swanctl mounts, generates
temporary credentials and verifies all eight profile combinations and their
address pools. This does not establish client tunnels or start xl2tpd.

## Validation and L2TP

validate.uc handles profile, account, address-pool and route constraints.
The controller supplies a network snapshot. The profile-only request excludes
accounts and the PSK. Run the v4 tests/validation.py file with argument
Validation.test_matrix from either checkout to compare the 105 common cases.

lns.uc checks both managed IPsec accept rules and the matching fallback drops
before starting the LNS. Listener readiness requires the configured address
and UDP port 1701 on a socket owned by the managed xl2tpd process. The init
script also runs the guard when starting independently of LuCI.

Run `python3 tests/lns_lab.py` in the same disposable guest as charon_lab.py.
It uses private mounts and a network namespace, a real nftables table and
a foreground xl2tpd. It substitutes service-control responses for procd,
checks missing rules and an unrelated socket, and does not connect clients.

## Remaining gates

- Migrate remaining process and network operations with rollback tests in an isolated network.
- Separate setup transactions from PKI callbacks and verify interrupted writes.
- Check both archive formats against the new crypto implementation, including
  revoked devices, before replacing any signing or recovery path.
- Verify SDK builds, upgrades and client connections before release.
