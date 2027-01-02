**English** | [简体中文](README.zh-CN.md)

# OpenWrt IPsec VPN Manager

[![Latest release](https://img.shields.io/github/v/release/lisiimage/openwrt-ipsec-vpn-manager?label=release)](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/latest) [![Downloads](https://img.shields.io/github/downloads/lisiimage/openwrt-ipsec-vpn-manager/total?color=168453)](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases) [![MIT](https://img.shields.io/badge/license-MIT-8250df)](LICENSE)

Run an IPsec VPN on your OpenWrt router and reach your NAS, home server, and other devices while you’re away. No separate server is required.

iPhone, iPad, Mac, and Windows 10/11 need no third-party software. On Android 11 and later, check whether your device offers [IKEv2 certificate authentication](#clients).

[Features](#intro) · [Requirements](#support) · [Installation](#install) · [Optional protocols](#legacy) · [Maintenance](#manage) · [Watch demo ▷](#demo)

<a name="demo"></a>

<table align="center"><tr><td width="540">

https://github.com/user-attachments/assets/71ec6526-0261-430b-b5cd-a3c83c382850

</td></tr></table>

<a name="intro"></a>

## 1. Why use IPsec VPN Manager?

### 1.1 Guided setup in LuCI

Enter your server address, choose what connected devices can access, and review the settings. The wizard writes the VPN configuration for you.

### 1.2 Why start with IKEv2?

- **Authentication.** Each device has its own certificate. The VPN supports AES-GCM encryption.
- **Fast connections.** A typical handshake takes two round trips.
- **Network switching.** Compatible phones can stay connected when switching between Wi-Fi and cellular data. Legacy mode disables this feature.
- **Device support.** Apple devices and Windows 10/11 can connect without extra software.

IKEv2 has an [extension for multiple key exchanges](https://www.rfc-editor.org/rfc/rfc9370.html) that can support post-quantum protection. This release does not enable it.

| Feature | IKEv2/IPsec | L2TP/IPsec | Cisco IPsec (XAuth) |
| --- | --- | --- | --- |
| Best for | **Everyday use** | Devices requiring L2TP | Clients requiring XAuth |
| Key exchange | IKEv2 | IKEv1 | IKEv1 main mode |
| Sign-in | Device certificate | Shared key and user credentials | Shared key and user credentials |
| Network changes | Can stay connected | Usually reconnects | Usually reconnects |
| Remove access | Revoke one certificate | Remove L2TP permission | Remove XAuth permission |

### 1.3 Key features

- **Web interface.** Select options in LuCI and click **Apply**.
- **Apple profiles.** Import a single profile on iOS, iPadOS, or macOS.
- **Per-device certificates.** Revoke a lost phone’s certificate without affecting other devices.
- **Access controls.** Allow internet access, home LAN access, or both. Everyone shares these settings.
- **Local management.** The router manages accounts, issues certificates, and creates encrypted backups.
- **HomeProxy.** If both access options are enabled, you can integrate HomeProxy running on the same router.

<a name="support"></a>

## 2. Requirements

### 2.1 Hardware and firmware

Supports **OpenWrt 25.12** and **ImmortalWrt 25.12** releases. Reserve at least **68 MB** of free storage.

The installer selects a package by CPU architecture and package ABI, regardless of device model. Both values must match the same row.

| CPU (uname -m) | Package ABI (DISTRIB_ARCH) |
| --- | --- |
| x86_64 | x86_64 |
| mips | mipsel_24kc |
| armv7l | arm_cortex-a15_neon-vfpv4 |
| aarch64 | aarch64_generic |
| aarch64 | aarch64_cortex-a72 |

IKEv2 connectivity was tested across multiple x86_64 releases. Other architectures have more limited coverage. [Test results](docs/v4-release-test-results.md)

### 2.2 Connecting from outside your home

| Home connection | What to do |
| --- | --- |
| Static public IPv4 | Use the address or a domain name. |
| Dynamic public IPv4 | Use dynamic DNS (DDNS) to keep your domain pointing to the current address. |
| Another router or modem handles the internet connection | Reserve a LAN address for OpenWrt. Forward UDP ports 500 and 4500 from the upstream device with the public IPv4 address. |
| Carrier-grade NAT (CGNAT) | Direct connections require an inbound mapping. DDNS alone cannot provide one. |

Allow IP protocol 50 for native ESP. Keep LuCI and UDP port 1701 off the public internet.

### 2.3 IPv6 limitations

Use a reachable public IPv4 address, including on dual-stack networks. IPv6-only access may come in a future release.

<a name="install"></a>

## 3. Installation and first connection

### 3.1 Open LuCI over HTTPS

Use `https://` to open the router’s admin page. The default address is `https://192.168.1.1`. If HTTPS is unavailable, update the package list under **System → Software**, install `luci-ssl`, and verify the certificate fingerprint before signing in.

HTTP access is read-only. Use HTTPS to change VPN settings and protect credentials and certificates.

### 3.2 Install the package

Back up the router under **System → Backup / Flash Firmware** and check its clock. If strongSwan or xl2tpd is already running, check the [release notes](docs/release.md) for conflicts.

Run `ssh root@192.168.1.1` on your computer, substituting your router’s address. Verify the SSH host fingerprint. Check the firmware version (DISTRIB_RELEASE), CPU architecture and package ABI against section 2.1.

```sh
cat /etc/openwrt_release
uname -m
```

**Option A · One-step installation**

Run this command on the router to download, verify, and run the installer.

```sh
(set -e; f=$(mktemp /tmp/ike.XXXXXX); trap 'rm -f "$f"' EXIT; wget -T 15 -O "$f" https://gitlab.com/lisiimage/ikevpn/-/raw/main/install.sh && echo "33732bbd489a466c2765fe54a3698cf9b68548383283a6b8b918d2b63a561c0b  $f" | sha256sum -c - && sh "$f")
```

Keep the pinned checksum above. The bootstrap script verifies the installer signature with `usign` and tries GitLab first, then GitHub for the same release.

- To check the environment, verify files, and simulate dependency resolution, change the final `sh "$f"` to `sh "$f" check`. This requires an existing APK index.
- Both modes check your public IPv4 via api.ipify.org or ipv4.icanhazip.com. A proxy may affect the result. Run `export IKE_SKIP_IP=1` first to skip the lookup. Redact IP addresses before sharing logs.

<details>
<summary>Short command and GitHub fallback</summary>

The short command trusts the initial HTTPS download without a pinned checksum. Prefer the verified command above.

```sh
wget -T 15 -O /tmp/ike.sh https://gitlab.com/lisiimage/ikevpn/-/raw/main/install.sh && sh /tmp/ike.sh
```

If GitLab is unreachable or usign is unavailable, verify the installer directly from GitHub. If verification fails, refresh this page or install locally. Do not skip verification.

```sh
(set -e; f=$(mktemp /tmp/ike.XXXXXX); trap 'rm -f "$f"' EXIT; wget -T 15 -O "$f" https://raw.githubusercontent.com/lisiimage/openwrt-ipsec-vpn-manager/main/install.sh && echo "8e4e485b3a5a688630462aa9687c6874040122e307feb38cd3167b40d6e5e8fc  $f" | sha256sum -c - && sh "$f")
```

</details>

**Option B · Upload the package and install locally**

1. Download the archive matching DISTRIB_ARCH from [GitHub Releases](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v4.0.2-r7). Verify its SHA-256 checksum.
2. Copy it to `/tmp/ike4.tar.gz` on the router using SCP.
3. Sign in over SSH, extract the archive, verify its contents, and run `install-v4.sh`.

<details>
<summary>Local installation commands and checksums</summary>

See the [checksum list](docs/v4-x86-install.md). The packages are not distribution-signed. Dependencies may require internet access.

On your computer, adjust the x86_64 filename and router address as needed.

```sh
scp -O ikev2-manager-4.0.2-r7-x86_64.tar.gz root@192.168.1.1:/tmp/ike4.tar.gz
ssh root@192.168.1.1
```

On the router, run the following commands.

```sh
mkdir -m 700 /tmp/ike4 && cd /tmp/ike4 &&
tar -xzf /tmp/ike4.tar.gz &&
sha256sum -c SHA256SUMS &&
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)"
```

</details>

After `Installed 4.0.2-r7` appears, sign back into LuCI and open **VPN → IPsec VPN Manager**.

### 3.3 Configure the VPN in the setup wizard

> Moving or reinstalling? [Restore your backup](#restore) before creating a new certificate authority (CA).

1. For a new installation, leave only **IKEv2** selected.
2. Enter your DDNS hostname, such as `vpn.example.com`, without a scheme or path. You can also use a static public IPv4 address.
3. Check internet and home LAN access, network interfaces, and address pools. Avoid overlap with either LAN.
4. Click **Review → Apply**. When initialization finishes, click **Done**.

<table align="center"><tr><td width="490">

https://github.com/user-attachments/assets/c7ec8472-f533-4f36-ab0f-982dba1b2dc1

</td></tr></table>

### 3.4 Issue a certificate for each device

> [!IMPORTANT]
> **In LuCI, open IKEv2 management → Add device.**

Enter a unique name such as `Phone-01`. Select the [installation format](#clients), then click **Issue certificate and generate profile → Download encrypted profile**.

> **Save the import password now. It appears only once.** You’ll need it whenever you reinstall this profile, but not for everyday connections. Send the password separately from the file, which contains a private key. If you lose the password, use **Export**. Renewing revokes the old certificate.

<table align="center"><tr><td width="490">

https://github.com/user-attachments/assets/91c3194d-d27a-432e-84be-ed533692745e

</td></tr></table>

<a name="clients"></a>

### 3.5 Connect your devices

| Device | Format in Add device |
| --- | --- |
| iPhone, iPad, Mac | Apple · .mobileconfig |
| Windows 10/11 | Windows · .p12 |
| Android with strongSwan | Android strongSwan · .sswan |

- **iPhone and iPad.** Download the profile in Safari or transfer it with AirDrop. Open **Settings → Profile Downloaded**, verify the source, install the profile, and turn on VPN.
- **Mac.** Open the profile and install it under **System Settings → General → Device Management**. Connect under **VPN**.
- **Android.** Some [Android 11 or later](https://source.android.com/docs/core/ota/modular-system/ipsec) devices offer IKEv2/IPSec RSA with manual certificate import. For a .sswan file, use **Import VPN profile** in [strongSwan VPN Client](https://docs.strongswan.org/docs/latest/os/androidVpnClientProfiles.html) and follow the certificate prompts.

<details>
<summary>Windows 10/11 · Certificate import and PowerShell commands</summary>

Import the .p12 file into **Local Computer → Personal**. Verify that the device certificate has a private key. If the root certificate is missing, export it in DER format from the certification path. Compare its SHA-256 fingerprint with the CA fingerprint in LuCI. Add only the verified root certificate to Trusted Root Certification Authorities.

Replace the example hostname below. Run these commands in PowerShell as administrator, then connect under **Settings → Network & Internet → VPN**.

```powershell
Add-VpnConnection -Name "Home-IKEv2" -ServerAddress "vpn.example.com" -TunnelType Ikev2 -AuthenticationMethod MachineCertificate -EncryptionLevel Required
Set-VpnConnectionIPsecConfiguration -ConnectionName "Home-IKEv2" -EncryptionMethod AES256 -IntegrityCheckMethod SHA256 -DHGroup Group14 -CipherTransformConstants AES256 -AuthenticationTransformConstants SHA256128 -PfsGroup None -Force
```

</details>

### 3.6 Verify the connection

Turn off Wi-Fi on your phone and connect over cellular data. Check **Online devices** in LuCI, then test your NAS and internet access according to the permissions you selected.

<a name="legacy"></a>

## 4. Optional protocols

### 4.1 When to use them

Use IKEv2 whenever possible. If your device requires L2TP/IPsec or Cisco IPsec, enable only the protocol it needs. Both use IKEv1 and allow older options such as SHA-1 and MODP 1024. They share a pre-shared key (PSK). Changing it requires updating both sets of clients.

In the wizard, select the protocol, generate a PSK and a user password, and save them separately. Later, grant protocol access under **Users and protocol permissions**, then enable the protocol under **Connection settings**. Enter the server address, PSK, username, and password on each client.

### 4.2 L2TP/IPsec

In Windows, open **Settings → Network & Internet → VPN → Add VPN**. Select L2TP/IPsec with a pre-shared key and MS-CHAPv2 for PPP authentication. If UDP 1701 is busy, verify that no other L2TP service needs it before releasing the port.

### 4.3 Cisco IPsec (XAuth)

Choose Cisco IPsec or IPsec XAuth PSK. Use IKEv1 main mode and leave the group name blank. Clients that support only aggressive mode cannot connect.

<a name="manage"></a>

## 5. Maintenance and recovery

### 5.1 Sessions and certificates

Check sessions under **Online devices**. Revoke a lost device’s certificate in IKEv2 management. After renewing a certificate, import the new profile on the device.

### 5.2 Access settings

For NAS access only, enable Home LAN and disable Internet. With both off, clients can establish a tunnel but cannot reach either network. These settings apply to everyone. Per-account LAN access may be added later.

<a name="restore"></a>

### 5.3 Encrypted backups and migration

Choose **Backup all** in the setup wizard. Store `ipsec-manager.enc` and its recovery key separately offline. **A lost key cannot be recovered.** Back up external firewall rules and proxy subscriptions separately.

Stop issuing certificates on the old router. Prepare matching interfaces on the new router. On an empty installation, choose **Restore backup**, upload the latest file, and enter the key. Click **Preview** and check the CA fingerprint, devices, and revocations before confirming.

### 5.4 Troubleshooting

<details>
<summary>Why is the VPN menu missing?</summary>

Sign back into LuCI over HTTPS and force a refresh. Run `ubus list | grep '^ike[.]'` and look for ike.setup, ike.manager, and ike.compat.

</details>

<details>
<summary>Why can’t I connect from outside my home?</summary>

Check DDNS, public IPv4 reachability, UDP ports 500 and 4500, the router clock, and certificate expiry. See the [installation guide](docs/v4-x86-install.md).

</details>

<details>
<summary>Why can’t I reach my NAS over the VPN?</summary>

Check Home LAN access, the selected interface, and overlapping subnets. Try the NAS by its LAN address. If that works, check DNS.

</details>

### 5.5 Upgrade or uninstall

Back up first and check the [release notes](docs/release.md). The installer supports in-place upgrades from 4.0.0-r1 and 4.0.0-r2.

<details>
<summary>Uninstall and keep your settings</summary>

After backing up, run this command to verify the installer and remove managed rules and packages. Sensitive data stays in `/etc/ike-manager` for future installations.

```sh
(set -e; f=$(mktemp /tmp/ike.XXXXXX); trap 'rm -f "$f"' EXIT; wget -T 15 -O "$f" https://gitlab.com/lisiimage/ikevpn/-/raw/main/install.sh && echo "33732bbd489a466c2765fe54a3698cf9b68548383283a6b8b918d2b63a561c0b  $f" | sha256sum -c - && sh "$f" remove)
```

</details>

---

[Releases](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases) · [Build from source](docs/v4-packaging.md) · [Report an issue](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/issues) · [MIT License](LICENSE)

Built with strongSwan, xl2tpd, and pppd. Inspired by [setup-ipsec-vpn](https://github.com/hwdsl2/setup-ipsec-vpn).
