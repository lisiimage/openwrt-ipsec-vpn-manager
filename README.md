# OpenWrt IPsec VPN Manager

[中文使用说明](#中文使用说明) · [English guide](#english-guide) · [Releases](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases)

在 OpenWrt 上通过 LuCI 管理 IKEv2、L2TP/IPsec 和 Cisco IPsec XAuth。证书签发、吊销、备份和日志均在路由器本机完成。

Manage IKEv2, L2TP/IPsec and Cisco IPsec XAuth from LuCI. Certificates, revocation, backups and logging run locally on OpenWrt. No container or external signing service is needed.

## 中文使用说明

### 1. 安装与升级

适用于使用 apk、fw4、procd 和 HTTPS LuCI 的 OpenWrt。已在 **OpenWrt 25.12.7 x86_64** 测试。需要 root、至少 64 MiB 可用系统空间、正确的系统时间和与内核匹配的软件源。其他架构、固件或运营商网络请先在备用设备上验证。已有 IPsec 服务请先做系统备份，并在维护窗口评估冲突。安装会加载 strongSwan、重启 rpcd，并可能使 LuCI 重新登录。

在路由器终端执行以下命令。先下载脚本，下载成功才执行。脚本会核对固定版本 APK 的 SHA-256，再通过系统软件源安装依赖。升级到此版本使用同一命令。升级前请下载最新全量备份。

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.2.1-r1/install.sh && sh /tmp/ipsec-install.sh
```

发布包未使用 OpenWrt 官方签名。请确认下载来源，查看 [Release](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v3.2.1-r1) 的校验文件。无法从路由器直接访问 GitHub 时，可将安装脚本和 APK 传到 /tmp，按下方“本地安装”示例执行。依赖软件源仍须可用。

### 2. 在 LuCI 初始化

从 3.3.0-r2 开始，统一入口为 **VPN → IPsec VPN 管理**。在页内切换 **初始化向导**、**IKEv2 管理** 和 **L2TP/Cisco IPsec管理**，无需重新加载页面。切换时保留未提交的输入，刷新或应用配置前请先保存其他标签中的修改。以下旧版菜单名称对应同名功能。

1. 从可信内网通过 HTTPS 登录 LuCI，进入 **VPN → IPsec Setup / 初始化向导**。已有加密备份请直接恢复，旧 NSS 用户先做[离线迁移](docs/migration.md)。新建 CA 后，原客户端不会自动信任新证书。
2. 启用 IKEv2 后只需选择一种服务器身份。**域名**适用于 DDNS，例如 `vpn.example.com`，只填主机名。公网 IP 变化时更新 DNS，身份不变，无需换证。**固定公网 IPv4** 直接填写长期不变的公网地址，证书使用 IP 类型的 SAN，无需 DDNS。上游有 NAT 时填写外部可达地址。变更身份请在 IKEv2 管理页换发服务器证书并更新客户端地址和远程标识。
3. 在 **VPN 客户端访问权限** 中独立勾选 **互联网** 和 **家庭局域网**。新安装默认全选，三种协议共用。两项都取消后可以建立隧道，但无法通过隧道访问网络。升级或恢复旧版备份时继续使用原出口规则，请重新核对两项权限并点击 **核对配置 → 确认应用** 切换至新规则。

   - 主路由自动选择 WAN 监听及上网，LAN 访问家庭网络。单网卡旁路由可共用同一个设备，插件按 IPv4 目标地址和出口区分权限，并自动做 NAT。
   - **高级设置** 可手动选择监听、互联网出口、家庭局域网接口，修改自动获取的 DNS 和三个互不重叠的私有 /24 地址池。选择监听设备可跟随地址变化。没有识别到合适接口时请手动选择。
   - 家庭局域网覆盖本机及经所选内网接口到达的私有 IPv4 网段（`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`）。仅开启互联网时仍允许向指定 DNS 的 TCP/UDP 53 端口发起查询。仅开启家庭局域网时请使用可达的内网 DNS。权限作用于进入隧道的流量，不会自动修改客户端分流设置。
4. 按需开启 L2TP/IPsec 或 Cisco XAuth。两者采用 IKEv1 主模式，共用一个 PSK。生成 PSK 和独立的用户密码，另行安全保存。仅用兼容协议时，无需服务器证书。点击 **核对配置 → 确认应用**。
5. 在 **VPN → IKEv2 VPN 管理** 签发设备证书，按月设置有效期。Apple 下载 mobileconfig，Android strongSwan 下载 sswan，Windows 下载 p12 后导入证书、配置 IKEv2 连接。下载文件和随机密码分开传递。重新导出复用原私钥。续签会吊销旧证书，需要重新安装。吊销后应另行断开已建立的会话。
6. 在 **VPN → L2TP/Cisco IPsec管理** 新增、修改或删除用户，独立控制每个账号的两项权限。两项均取消即停用。关闭协议后才能移除其最后一个授权账号。轮换 PSK 会断开两类兼容连接，收回权限或改密会断开受影响协议的所有会话。若系统空白 xl2tpd 占用端口，确认无其他业务后再使用页面的“释放系统 L2TP 端口”。

**DDNS 失效时**，兼容客户端可直接填写当前可达的公网 IPv4、PSK、账号和密码。L2TP 使用 MS-CHAPv2。Cisco 使用 IKEv1 XAuth PSK 主模式，组名留空。客户端只支持激进模式时无法使用。公网 IP 变化后需在客户端更新地址。上游 NAT 需转发 UDP 500 和 4500，原生 ESP 路径还需允许 IP 协议 50。不要转发明文 UDP 1701。运营商 CGNAT 仍可能阻止入站连接。

### 3. 加密备份、恢复及卸载

- 在向导点击 **全量加密备份**，下载 `ipsec-manager.enc`，将一次性恢复密钥另存。AES-256-GCM 归档包含本项目管理的三种协议配置、服务器身份、监听、DNS、出口、网络访问权限、地址池、证书和可用私钥、CRL、PSK、用户及权限。密钥遗失无法找回。独立配置的第三方 VPN、整个系统、外部防火墙和系统日志不包含在内。
- 在**空实例**选择“从备份恢复”，上传文件，输入密钥，预览指纹、用户数和吊销记录，核对后确认。仅使用最新备份，旧端应停写。恢复会重建服务与防火墙，原监听和出口设备须存在。上限 16 MiB。旧版仅 PKI 备份不含网络或兼容账号，导入后请补齐。
- 卸载前下载备份，执行 `sh /tmp/ipsec-install.sh remove`。该命令先移除受管服务与规则，保留 `/etc/ike-manager` 中的敏感状态。重新安装会加载保留数据。若要从备份全新恢复，使用空设备，或在卸载后将原目录安全移至受保护的离线位置。不要直接执行 apk del 跳过清理。
- 管理目录包含明文私钥和密码，仅授权可信管理员。系统快照同样含敏感数据。证书吊销列表每六小时检查，剩余两天内自动续期。若加载失败，查看页面警告和下方日志命令。避免在未确认加载时继续对外提供认证。

### 4. 在线设备和日志

源码版 3.3.0 起，在 **IKEv2 VPN 管理** 或 **L2TP/Cisco IPsec管理** 查看在线设备。页面可见时每 5 秒更新，返回标签页时立即刷新。点击对应行的 **断开 → 确认断开** 仅结束当前连接，不会停用账号或吊销证书。设备可能自动重连。升级时 L2TP 服务会重新加载，请在维护窗口操作。

- L2TP 仅统计已登录的 PPP 会话。XAuth 和 IKEv2 需要已安装的数据隧道。上传和下载按客户端方向显示，取自当前 PPP 接口或 IPsec 数据隧道，重新连接或重建隧道时可能归零。
- IKEv2 初次等待流量和探测期间显示“待确认”，不计入在线。正常断开在下次刷新时移除。网络突然中断时需要等待协议探测超时，短暂保留的 IPsec 会话不代表设备仍在传输数据。

- 在 **VPN → L2TP/Cisco IPsec管理 → 近期认证与配置日志** 查看最近 30 条匹配记录。页面可见时每 5 秒刷新，展开后仍会更新。初始化向导和“L2TP/Cisco IPsec管理”页的操作均会显示。`result=ok` 表示操作成功，`result=failed` 表示失败。“暂无记录”表示系统日志中没有匹配项，读取失败会单独提示。系统日志可能因重启或轮转而丢失。
- 如果 macOS 连接后立刻断开，日志提示 `No certificate payload received`，升级至本版后用原配置重连即可。服务端会主动发送 IKEv2 服务器证书，证书身份和 CA 不变时无需重新签发。LuCI 显示的是服务端会话，客户端拒绝响应后可能短暂保留，需结合客户端状态和双向流量判断。

## English guide

### 1. Install or upgrade

Tested on **OpenWrt 25.12.7 x86_64** with apk, fw4, procd and HTTPS LuCI. Use root, at least 64 MiB of free system storage, a correct clock and package feeds matching the running kernel. Test other targets on a spare router first. Back up your router before changing an existing IPsec installation. The installer starts strongSwan and restarts rpcd. You may have to sign in again.

Run this on the router. Use the same command to upgrade to this version after downloading a current backup.

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.2.1-r1/install.sh && sh /tmp/ipsec-install.sh
```

The script checks the pinned APK SHA-256 before installing dependencies from your configured feeds. The APK is unsigned. Verify the source and review the [release checksums](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v3.2.1-r1). If GitHub is unreachable from the router, transfer both files to /tmp and use the local installation command below. Dependency feeds must still be reachable.

### 2. Configure and connect

Starting with 3.3.0-r2, open **VPN → IPsec VPN 管理** and switch between **初始化向导** (Setup), **IKEv2 管理** (IKEv2) and **L2TP/Cisco IPsec管理** (L2TP/XAuth). Switching tabs preserves unsaved inputs. Save edits before reloading or applying settings in another tab. The older menu names below refer to the same features.

1. Sign in over HTTPS from a trusted LAN. Open **VPN → IPsec Setup**. Restore existing backups before initialization. For NSS, follow the [offline migration guide](docs/migration.md). A new CA changes the client trust chain.
2. Choose one IKEv2 identity. **Domain** supports DDNS. Enter only a hostname such as `vpn.example.com`. Update DNS when the public IP changes and keep the same certificate. **Static public IPv4** uses an IP subject alternative name and needs no DNS record. Behind NAT enter the reachable external address. If the identity changes, replace the server certificate under IKEv2 and update the address and remote ID on clients.
3. Under **Client access**, select **Internet** and **Home LAN** independently. Fresh setups enable both for all three protocols. With both off, tunnels can connect but carry no user traffic. Upgrades and older backups retain the legacy egress rules until you check both settings and click **Review → Apply**.

   - A main router uses WAN for listening and Internet access and LAN for the home network. A single-NIC gateway can share one device. The firewall checks IPv4 destination and output device and applies NAT automatically.
   - **Advanced** lets you override the listener, Internet and LAN devices, prefilled DNS and three distinct private /24 pools. Device listeners follow address changes. Select interfaces manually if auto-detection is inconclusive.
   - Home LAN covers the router and private destinations reached via the selected LAN device (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`). Internet-only mode still permits the configured resolver on TCP/UDP port 53. For LAN-only use a reachable local resolver. These rules govern traffic inside the tunnel and do not change client split routing.
4. Optionally enable L2TP/IPsec and Cisco XAuth. These IKEv1 Main Mode profiles share a PSK. Generate a separate password for the first account. Save the credentials before clicking **Review → Apply**. No certificate is required for compatibility-only setups.
5. Open **IKEv2 VPN 管理** to issue client certificates by month. Download mobileconfig for Apple, sswan for Android strongSwan or p12 for Windows. On Windows, import the identity and configure the IKEv2 profile separately. Deliver the password separately. Re-export keeps the original key. Renewal revokes the old certificate and requires a new profile. Disconnect existing sessions separately after revocation.
6. Use **L2TP/Cisco IPsec管理** to add, edit or delete users and assign protocol access independently. Clear both permissions to disable an account. Switch off a protocol before removing its last user. PSK rotation disconnects both compatibility profiles. Password changes and permission removal disconnect all sessions on affected profiles. Only release an unused stock xl2tpd instance after checking for other users of that service.

**When DDNS fails**, enter the current reachable public IPv4 directly on compatibility clients. Use the PSK, username and password with L2TP/MS-CHAPv2 or Cisco IKEv1 XAuth PSK Main Mode with a blank group name. Aggressive-only clients are unsupported. Update the client address when it changes. Behind upstream NAT, forward UDP 500 and 4500. Allow IP protocol 50 for native ESP where needed. Never forward plaintext UDP 1701. Carrier-grade NAT may still prevent inbound access.

### 3. Backup, restore and remove

- Choose **Backup all**, download `ipsec-manager.enc` and store the one-time recovery key separately. AES-256-GCM protects all managed profiles, server identity, listener, DNS, egress, network permissions, pools, certificates, available private keys, CRL, PSK, users and permissions. There is no key recovery service. Other VPNs, unrelated firewall rules, firmware and system logs are outside this archive.
- On an **empty instance**, choose **Restore backup**, select the archive and key, preview the CA fingerprint, account and revocation counts, then confirm. Use the latest archive only and stop the previous issuer first. Restore regenerates managed services and rules. Referenced network devices must exist. Maximum archive size is 16 MiB. Older PKI-only backups require separate network and user setup.
- Download a backup before running `sh /tmp/ipsec-install.sh remove`. The script removes managed runtime configuration and retains sensitive state under `/etc/ike-manager`. Reinstallation reuses retained state. To restore elsewhere use a clean router, or move the retained directory to protected offline storage after uninstalling. Direct apk removal skips cleanup.
- Restrict administration to trusted users. Local files and system snapshots contain unencrypted secrets. CRLs are checked every six hours and renewed within two days of expiry. If loading fails, review the warning and verify enforcement before accepting new connections.

### 4. Live sessions and logs

Starting with source version 3.3.0, open **IKEv2 VPN 管理** or **L2TP/Cisco IPsec管理** to view live sessions. Visible pages refresh every five seconds and on tab return. Choose **断开 → 确认断开** to end just that session. Credentials remain valid and clients may reconnect. Schedule upgrades during a maintenance window because L2TP reloads.

- L2TP counts authenticated PPP calls. XAuth and IKEv2 require installed data tunnels. Upload and download are from the client perspective. Counters reflect the current PPP interface or IPsec data tunnel and can reset on reconnect or rekey.
- New IKEv2 sessions awaiting initial traffic and sessions undergoing liveness probes show as pending and are excluded from the online count. Clean disconnects disappear on the next refresh. Abrupt link failures require protocol timeouts.

- Open **VPN → L2TP/Cisco IPsec管理 → 近期认证与配置日志** for the last 30 matching authentication, wizard and compatibility events. The visible page refreshes every 5 seconds even with the log expanded. Look for `result=ok` or `result=failed`. Read errors are shown separately from an empty log. Reboots and log rotation may remove events.
- If macOS disconnects with `No certificate payload received`, upgrade and retry the existing profile. The server now sends its IKEv2 certificate even without a certificate request. No reissue is needed for this fix if the CA and identity are unchanged. LuCI shows server-side sessions, which can linger after a client rejects the response. Check client status and bidirectional traffic.

## 本地安装与诊断 / Local install and diagnostics

```sh
# Local files copied from the release
sh /tmp/ipsec-install.sh /tmp/luci-app-ikev2-manager-3.2.1-r1.apk 2b6fb54638567a153bdb8c1ad2d47a1ac90a51312ff2a29b97b3185d8bb7325d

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
