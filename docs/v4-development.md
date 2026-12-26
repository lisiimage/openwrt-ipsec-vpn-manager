# v4 development checks

The release test campaign is closed. See the [final results](v4-release-test-results.md) for completed cases, exclusions and version coverage. The commands below are reference material.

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
Failure never falls back to a numeric PID signal. A missing or non-executable helper fails closed.

Build the production helper with `make -C src CC="$TARGET_CC"` on a Linux
toolchain with pidfd syscall definitions. Do not put target binaries in the
noarch package.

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

The ucode controller passes validated network fields to firewall.uc before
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

## Native helpers

Build with an OpenSSL 3 development sysroot for the target. Use the target
compiler, include path and linker flags when cross-compiling. Copy only the
resulting executables to the test guest under dist/. Never put target binaries
in the noarch package. On a Linux development system with matching libraries:

```sh
make -C src
mkdir -p dist
cp src/ike-archive src/ike-crypto dist/
python3 tests/native_archive.py
python3 tests/native_pki.py
```

The noarch package requires the matching native core. Python files in the
source tree are test references excluded from both APKs. Neither RPCs nor
the maintenance service use Python on the router.

ike-archive reads raw plaintext for seal and a 32-byte key followed by the
archive for open. Only seal prepends the generated key to its output.
ike-crypto reads NUL-terminated text fields on stdin, up to 16 MiB per request.
Only the operation name goes on the command line. Times are Unix seconds.
Certificate requests take a name, current time, expiry and, for non-CA
requests, the issuer key and certificate. Output is a PKCS#8 PEM key followed
by a PEM certificate. CRL requests take a key, CA, current time, next update,
new number, previous CRL and optional decimal serial (empty fields allowed
for the last two). Bundle requests take a key, leaf, CA, name and password.
The apple operation preserves the existing mobileconfig import settings.

The inventory operation reads the CA and server certificates, their keys
(empty fields for absent keys), the CRL and zero or more client certificates.
It checks key matches and the CRL signature. The reply contains metadata in
request order. Device names and exportability are added by ucode.

Use the matching 4.0.0_pre4 core with this checkout. Earlier development
binaries lack identity validation. With the helper installed, ike.manager handles
list, issue, export, delete, renew, revoke and refresh in ucode. It locks state across the entire transaction and
commits a newly issued identity only after its requested export succeeds.
The RPC tests compare inventory with the Python reader and open all three
profile formats using temporary identities. Initialization, server replacement, offline import and
restoration use identity.uc. The validate operation verifies the CA,
key matches, certificate signatures and purposes, server identity, serial
uniqueness, client names and the complete CRL before publication.

The rotate operation takes the same fields as crl, with the final serial in
hexadecimal to avoid converting large serials to ucode integers. check-crl
takes the CA certificate, candidate CRL and previously published CRL (empty
on first publication). active-crl takes the CA, candidate CRL and swanctl PEM
listing. Both checks require a valid CA signature. A new CRL must include
all earlier revocations. A same-number replacement must be identical.

After a renewal or revocation the manager retains committed state if loading
credentials fails. The pending marker tells maintain to retry. It is removed
only after verifying the active CRLs for the CA. A failed renewal returns no
credentials. After retrying refresh, export the renewed identity from the
device list. Existing tunnels require a separate disconnect. The maintenance
script uses jsonfilter to check the RPC loaded flag.

On a disposable OpenWrt guest with the prerequisites for charon_lab.py, run

```sh
python3 tests/pki_rpc.py
TEST_NATIVE_PKI=1 TEST_NATIVE_ARCHIVE=1 python3 tests/restore_lab.py
```

The lab copies both helpers into a private tree and exercises setup, repeated
save, issuance, revocation, download, retirement, upload and restore. It
compares the restored state with the original, including the CRL. It substitutes
service scripts and fw4 while running real charon and nft in isolation.

## Remaining gates

- Verify power interruption and rollback across setup and PKI writes.
- Test service startup after reboot, full-system upgrades and rollback.
- Verify SDK packages, upgrades, removal and client connections before release.

## OpenWrt SDK core package

Use a clean SDK with the base feed matching its pinned revision, including
package/libs/openssl. From this checkout, set SDK to the absolute SDK path
and stage only the native sources and recipe:

```sh
set -eu
dest="${SDK:?set SDK}/package/ikev2-manager-core"
mkdir -p "$dest/src"
cp openwrt/Makefile "$dest/"
cp src/Makefile src/*.c "$dest/src/"
cd "$SDK"
echo 'CONFIG_PACKAGE_ikev2-manager-core=m' >> .config
make defconfig
make -j2 package/ikev2-manager-core/compile V=s
find bin/packages -name 'ikev2-manager-core-*.apk'
```

The 25.12.7 x86_64 SDK produced a development core package depending on
libc and libopenssl3. The three executables belong in /usr/libexec/ike-manager.
The package alone does not provide the LuCI application. Use an isolated
guest to test the extracted helpers in dist/ before installation. Run
`TEST_NATIVE_ARCHIVE=1 sh tests/run.sh` as well as the native and restore tests
above. This additionally checks a backup over 4 MiB and a failed helper.
With ike-archive installed, the wizard uses ucode and OpenSSL to create
and open archives. The digest is calculated by sha256sum on the same bytes
submitted to OpenSSL. Restore rechecks the digest, requires an empty instance
and keeps the upload available for retry on application failure.

## Recovery and removal

Configuration-only saves without a CA use the same commit and rollback
logic as ike.compat. Recovery checks the archive digest again before activation.
After a failed network update, state and credential files are restored and
the uploaded archive is retained for retry.

The CLI-only retire operation removes the managed connection, four managed
PEM files and temporary transfers while preserving the JSON state. Failed
credential reloads trigger restoration of the saved files and service state.
Temporary downloads are discarded even if retirement fails.

Run `TEST_NATIVE_ARCHIVE=1 python3 tests/wizard.py` to exercise the
configuration-only path with the Python adapter removed from the fixture.
The isolated restore lab also previews a legacy archive, checks both SHA-256
digests, injects a firewall reload failure and retries with the same upload.
These tests exercise process-level errors. They do not simulate power loss.


## Test the packaged pair

On the SDK build host, run `APK="$SDK/staging_dir/host/bin/apk" sh build.sh`
from the project root with permission to stage files owned by root. Copy
the new core APK and noarch APK to dist/ in the isolated test checkout.
Use a disposable guest with v3 already installed and its dependencies present.

```sh
sh tests/package_lab.sh
python3 tests/chroot_lab.py
```

The package lab copies only package metadata into a temporary root and
disables scripts and repository access. It retains dependencies in the
copied world for offline reinstall. The chroot test extracts the pair into a
minimal filesystem without Python, starts private ubusd and rpcd instances,
and verifies the three RPC registrations. It exercises certificate operations
and chunked backup download over ubus with a private charon. Python drives
the test from outside the jail. Neither test exercises procd boot or a browser
session.
See [preview installation and limits](v4-preview.md).
