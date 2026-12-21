# OpenWrt IPsec VPN Manager

[中文使用说明](#中文使用说明) · [English guide](#english-guide) · [Releases](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases)

在 OpenWrt 上通过 LuCI 管理 IKEv2、L2TP/IPsec 和 Cisco IPsec XAuth。证书签发、吊销、备份和日志均在路由器本机完成。

Manage IKEv2, L2TP/IPsec and Cisco IPsec XAuth from LuCI. Certificates, revocation, backups and logging run locally on OpenWrt. No container or external signing service is needed.

## 中文使用说明

### 1. 安装与升级

适用于使用 apk、fw4、procd 和 HTTPS LuCI 的 OpenWrt。已在 **OpenWrt 25.12.7 x86_64** 测试。需要 root、至少 64 MiB 可用系统空间、正确的系统时间和与内核匹配的软件源。其他架构、固件或运营商网络请先在备用设备上验证。已有 IPsec 服务请先做系统备份，并在维护窗口评估冲突。安装会加载 strongSwan、重启 rpcd，并可能使 LuCI 重新登录。

在路由器终端执行以下命令。先下载脚本，下载成功才执行。脚本会核对固定版本 APK 的 SHA-256，再通过系统软件源安装依赖。升级到此版本使用同一命令。升级前请下载最新全量备份。

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.1.0-r1/install.sh && sh /tmp/ipsec-install.sh
```

发布包未使用 OpenWrt 官方签名。请确认下载来源，查看 [Release](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v3.1.0-r1) 的校验文件。无法从路由器直接访问 GitHub 时，可将安装脚本和 APK 传到 /tmp，按下方“本地安装”示例执行。依赖软件源仍须可用。

### 2. 在 LuCI 初始化

1. 从可信内网通过 HTTPS 登录 LuCI，进入 **VPN → IPsec Setup / 初始化向导**。已有加密备份请直接恢复，旧 NSS 用户先做[离线迁移](docs/migration.md)。新建 CA 后，原客户端不会自动信任新证书。
2. 启用 IKEv2 后只需选择一种服务器身份。**域名**适用于 DDNS，例如 `vpn.example.com`，只填主机名。公网 IP 变化时更新 DNS，身份不变，无需换证。**固定公网 IPv4** 直接填写长期不变的公网地址，证书使用 IP 类型的 SAN，无需 DDNS。上游有 NAT 时填写外部可达地址。变更身份请在 IKEv2 管理页换发服务器证书并更新客户端地址和远程标识。
3. 首次设置时，监听和转发默认选择已上线且只有一个 IPv4 的 WAN 设备。监听指路由器本机接收连接的接口，选择设备可跟随地址更新，也可固定到下拉列表中的某个本机 IPv4。转发会允许客户端访问该出口并启用 NAT，可选“不转发”限制为本机访问。没有可用 WAN 时请手动选择，单网卡旁路部署请核实内网访问范围。DNS 优先预填 WAN 提供的 IPv4，其次使用其他在线接口的 DNS，可手动修改，保存后不自动替换。**高级设置**中可修改三个互不重叠的私有 /24 地址池，避开 LAN、其他 VPN 和客户端网络。
4. 按需开启 L2TP/IPsec 或 Cisco XAuth。两者采用 IKEv1 主模式，共用一个 PSK。生成 PSK 和独立的用户密码，另行安全保存。仅用兼容协议时，无需服务器证书。点击 **核对配置 → 确认应用**。
5. 在 **VPN → IKEv2 VPN 管理** 签发设备证书，按月设置有效期。Apple 下载 mobileconfig，Android strongSwan 下载 sswan，Windows 下载 p12 后导入证书、配置 IKEv2 连接。下载文件和随机密码分开传递。重新导出复用原私钥。续签会吊销旧证书，需要重新安装。吊销后应另行断开已建立的会话。
6. 在 **VPN → IPsec 兼容接入** 新增、修改或删除用户，独立控制每个账号的两项权限。两项均取消即停用。关闭协议后才能移除其最后一个授权账号。轮换 PSK 会断开两类兼容连接，收回权限或改密会断开受影响协议的所有会话。若系统空白 xl2tpd 占用端口，确认无其他业务后再使用页面的“释放系统 L2TP 端口”。

**DDNS 失效时**，兼容客户端可直接填写当前可达的公网 IPv4、PSK、账号和密码。L2TP 使用 MS-CHAPv2。Cisco 使用 IKEv1 XAuth PSK 主模式，组名留空。客户端只支持激进模式时无法使用。公网 IP 变化后需在客户端更新地址。上游 NAT 需转发 UDP 500 和 4500，原生 ESP 路径还需允许 IP 协议 50。不要转发明文 UDP 1701。运营商 CGNAT 仍可能阻止入站连接。

### 3. 加密备份、恢复及卸载

- 在向导点击 **全量加密备份**，下载 `ipsec-manager.enc`，将一次性恢复密钥另存。AES-256-GCM 归档包含本项目管理的三种协议配置、服务器身份、监听、DNS、出口、地址池、证书和可用私钥、CRL、PSK、用户及权限。密钥遗失无法找回。独立配置的第三方 VPN、整个系统、外部防火墙和系统日志不包含在内。
- 在**空实例**选择“从备份恢复”，上传文件，输入密钥，预览指纹、用户数和吊销记录，核对后确认。仅使用最新备份，旧端应停写。恢复会重建服务与防火墙，原监听和出口设备须存在。上限 16 MiB。旧版仅 PKI 备份不含网络或兼容账号，导入后请补齐。
- 卸载前下载备份，执行 `sh /tmp/ipsec-install.sh remove`。该命令先移除受管服务与规则，保留 `/etc/ike-manager` 中的敏感状态。重新安装会加载保留数据。若要从备份全新恢复，使用空设备，或在卸载后将原目录安全移至受保护的离线位置。不要直接执行 apk del 跳过清理。
- 管理目录包含明文私钥和密码，仅授权可信管理员。系统快照同样含敏感数据。证书吊销列表每六小时检查，剩余两天内自动续期。若加载失败，查看页面警告和下方日志命令。避免在未确认加载时继续对外提供认证。

## English guide

### 1. Install or upgrade

Tested on **OpenWrt 25.12.7 x86_64** with apk, fw4, procd and HTTPS LuCI. Use root, at least 64 MiB of free system storage, a correct clock and package feeds matching the running kernel. Test other targets on a spare router first. Back up your router before changing an existing IPsec installation. The installer starts strongSwan and restarts rpcd. You may have to sign in again.

Run this on the router. Use the same command to upgrade to this version after downloading a current backup.

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.1.0-r1/install.sh && sh /tmp/ipsec-install.sh
```

The script checks the pinned APK SHA-256 before installing dependencies from your configured feeds. The APK is unsigned. Verify the source and review the [release checksums](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v3.1.0-r1). If GitHub is unreachable from the router, transfer both files to /tmp and use the local installation command below. Dependency feeds must still be reachable.

### 2. Configure and connect

1. Sign in over HTTPS from a trusted LAN. Open **VPN → IPsec Setup**. Restore existing backups before initialization. For NSS, follow the [offline migration guide](docs/migration.md). A new CA changes the client trust chain.
2. Choose one IKEv2 identity. **Domain** supports DDNS. Enter only a hostname such as `vpn.example.com`. Update DNS when the public IP changes and keep the same certificate. **Static public IPv4** uses an IP subject alternative name and needs no DNS record. Behind NAT enter the reachable external address. If the identity changes, replace the server certificate under IKEv2 and update the address and remote ID on clients.
3. On first setup both selectors default to the active WAN device if it has exactly one IPv4. Listen selects the router's local endpoint. Choose a device to follow address changes or pin a listed local IPv4. Egress allows forwarding and NAT towards that network. Select **No forwarding** for router-only access. Without a usable WAN, select manually and verify LAN exposure on single-interface routers. DNS is prefilled from WAN or another active interface. You can edit it and saved values are preserved. Under **Advanced**, keep the three private /24 pools distinct and separate from LAN, other VPNs and client networks.
4. Optionally enable L2TP/IPsec and Cisco XAuth. These IKEv1 Main Mode profiles share a PSK. Generate a separate password for the first account. Save the credentials before clicking **Review → Apply**. No certificate is required for compatibility-only setups.
5. Open **IKEv2 VPN 管理** to issue client certificates by month. Download mobileconfig for Apple, sswan for Android strongSwan or p12 for Windows. On Windows, import the identity and configure the IKEv2 profile separately. Deliver the password separately. Re-export keeps the original key. Renewal revokes the old certificate and requires a new profile. Disconnect existing sessions separately after revocation.
6. Use **IPsec 兼容接入** to add, edit or delete users and assign protocol access independently. Clear both permissions to disable an account. Switch off a protocol before removing its last user. PSK rotation disconnects both compatibility profiles. Password changes and permission removal disconnect all sessions on affected profiles. Only release an unused stock xl2tpd instance after checking for other users of that service.

**When DDNS fails**, enter the current reachable public IPv4 directly on compatibility clients. Use the PSK, username and password with L2TP/MS-CHAPv2 or Cisco IKEv1 XAuth PSK Main Mode with a blank group name. Aggressive-only clients are unsupported. Update the client address when it changes. Behind upstream NAT, forward UDP 500 and 4500. Allow IP protocol 50 for native ESP where needed. Never forward plaintext UDP 1701. Carrier-grade NAT may still prevent inbound access.

### 3. Backup, restore and remove

- Choose **Backup all**, download `ipsec-manager.enc` and store the one-time recovery key separately. AES-256-GCM protects all managed profiles, server identity, listener, DNS, egress, pools, certificates, available private keys, CRL, PSK, users and permissions. There is no key recovery service. Other VPNs, unrelated firewall rules, firmware and system logs are outside this archive.
- On an **empty instance**, choose **Restore backup**, select the archive and key, preview the CA fingerprint, account and revocation counts, then confirm. Use the latest archive only and stop the previous issuer first. Restore regenerates managed services and rules. Referenced network devices must exist. Maximum archive size is 16 MiB. Older PKI-only backups require separate network and user setup.
- Download a backup before running `sh /tmp/ipsec-install.sh remove`. The script removes managed runtime configuration and retains sensitive state under `/etc/ike-manager`. Reinstallation reuses retained state. To restore elsewhere use a clean router, or move the retained directory to protected offline storage after uninstalling. Direct apk removal skips cleanup.
- Restrict administration to trusted users. Local files and system snapshots contain unencrypted secrets. CRLs are checked every six hours and renewed within two days of expiry. If loading fails, review the warning and verify enforcement before accepting new connections.

## 本地安装与诊断 / Local install and diagnostics

```sh
# Local files copied from the release
sh /tmp/ipsec-install.sh /tmp/luci-app-ikev2-manager-3.1.0-r1.apk 5ea857c1a49b4ad0110d3f51ef0cbab2f3fa9cc11c560e0d19a168ce211a4f71

ubus call ike.setup status
ubus call ike.compat status
swanctl --list-conns
swanctl --list-sas
swanctl --list-certs --type x509_crl
logread -e ike-pki
logread -e ike-compat
logread -e ike-setup
```

## 开发与限制 / Development and limitations

使用 Linux apk-tools 3 的 mkpkg，以 root 或 fakeroot 执行 `APK=/path/to/apk.static sh build.sh`。本地测试需要 Python 3.11+ 和 cryptography 46。执行 `sh tests/run.sh`。有 NSS 工具时测试临时证书库。测试不需要生产数据。

Build on Linux using apk-tools 3 with mkpkg as root or under fakeroot. Run `APK=/path/to/apk.static sh build.sh`. Run `sh tests/run.sh` with Python 3.11+ and cryptography 46. NSS utilities enable an extra temporary-database test. The tests require no production data.

应用配置会重载 fw4 和 swanctl，请持久化自定义规则。保留名称 im-v2、im-l2tp、im-xauth 和 reqid 27101–27103。旧协议含 SHA-1、MODP 1024 兼容提案，按需启用。隔离环境已用 strongSwan 客户端验证，尚未覆盖真实公网和所有厂商客户端。

Configuration reloads fw4 and swanctl. Persist custom rules and reserve im-v2, im-l2tp, im-xauth and reqids 27101–27103. Legacy proposals include SHA-1 and MODP 1024. Enable only when needed. Isolated strongSwan clients were used for integration testing. Public Internet paths and vendor clients require separate validation.

Inspired by [setup-ipsec-vpn](https://github.com/hwdsl2/setup-ipsec-vpn). Built for OpenWrt with strongSwan, xl2tpd and pppd.
