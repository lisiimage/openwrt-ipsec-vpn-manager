# OpenWrt IPsec VPN Manager

> **4.0.2-r7** · [新手安装](docs/v4-x86-install.md) · [发布说明 / Release notes](docs/release.md) · [测试范围](docs/v4-release-test-results.md) · [源码构建](docs/v4-packaging.md) · [三渠道维护](docs/shared-release.md)

[中文使用说明](#中文使用说明) · [English guide](#english-guide) · [v4.0.2-r7](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v4.0.2-r7)

在 OpenWrt 的 LuCI 网页中管理 IKEv2、L2TP/IPsec 和 Cisco IPsec XAuth。证书签发、吊销、用户管理与加密备份都在路由器本机完成。

Manage IKEv2, L2TP/IPsec and Cisco IPsec XAuth in LuCI. Certificate issuance, revocation, accounts and encrypted backups run locally without containers or an external signing service.

|平台 / Platform|DISTRIB_TARGET|DISTRIB_ARCH|
|---|---|---|
|x86_64|x86/64|x86_64|
|ARM64|armsr/armv8|aarch64_generic|
|树莓派 4B / Pi 4B (OpenWrt 25.12.7)|bcm27xx/bcm2711|aarch64_cortex-a72|
|NanoPi R2S / R4S / R5S|rockchip/armv8|aarch64_generic|
|ARMv7|armsr/armv7|arm_cortex-a15_neon-vfpv4|
|MIPSLE|malta/le|mipsel_24kc|

**一键安装支持 OpenWrt 25.12.7 和 ImmortalWrt 25.12.2，树莓派 4B 仅支持 OpenWrt 25.12.7。** 安装器 v4.0.2-r7 对应应用 4.0.2-r7。树莓派 4B 已实机验证安装。NanoPi 三款已核对官方固件并模拟测试脚本，未做实机验证。其他型号及定制固件请勿强装。

**Installer v4.0.2-r7 installs app 4.0.2-r7.** Use OpenWrt 25.12.7 or ImmortalWrt 25.12.2. Pi 4B was tested on hardware with OpenWrt 25.12.7 only. NanoPi coverage is limited to official firmware metadata and simulated installer tests. Check the exact target, ABI and board ID.

## 中文使用说明

第一次使用，按第 1～5 步完成 IKEv2 即可。只有旧设备需要账号和共享密钥时，再看第 6 步。

### 1. 准备路由器，用 HTTPS 登录 LuCI

- 按上表核对平台和固件版本。需要 LuCI、apk、fw4、procd、root 权限、至少 64 MiB 可用系统空间、正确的时间和可用的匹配软件源。仅有 opkg 的旧系统不能直接运行脚本。
- 电脑连到路由器的可信内网。下文以 `192.168.1.1` 为例，换成自己路由器的管理地址。先在 **系统 → 备份与升级** 备份系统。已有 strongSwan 或 xl2tpd 服务时先核对端口和配置。
- 从外网连回家，需要能从公网访问的 IPv4。动态 IP 建议先配置 DDNS，让固定域名始终指向当前公网 IP。旁路由或上游有 NAT 时，固定 VPN 路由器的内网 IP，将上游 **UDP 500、4500** 转发到它。原生 ESP 还需要允许 IP 协议 50。不要向公网开放 UDP 1701 或 LuCI。运营商共享公网地址（CGNAT）可能无法接收入站连接。

**通过 HTTP 打开 VPN 页面只能查看，不能配置、签发或导出。** 用浏览器打开 `https://192.168.1.1/`。如果已经能登录，跳到下面第 3 项。

1. 如果 HTTPS 无法打开，先从内网登录 LuCI，选择 **系统 → 软件包（Software）→ 更新列表**，搜索并安装 `luci-ssl`。已安装可跳过。安装后重新尝试 HTTPS，必要时在 **系统 → 启动项** 重启 `uhttpd`，网页将短暂断开。
2. 若仍不通，检查自定义 HTTPS 端口。安装了 `luci-app-uhttpd` 的系统可在 **服务 → uHTTPd** 查看 HTTPS 监听地址和端口。使用实际端口访问，例如 `https://192.168.1.1:8443/`。自签名证书可能触发浏览器警告，请先核实设备地址及证书指纹。
3. **确认 HTTPS 能登录后**，打开 **系统 → 管理权（Administration）→ HTTP(S) 访问（HTTP(S) Access）**，勾选 **重定向到 HTTPS（Redirect to HTTPS）**，保存并应用。自动跳转可选，找不到该项时直接使用 HTTPS 网址即可。[OpenWrt HTTPS 说明](https://lists.openwrt.org/pipermail/openwrt-announce/2021-September/000021.html)

### 2. 运行一键安装脚本

> 支持全新安装或从 4.0.0-r1、r2 原地升级。升级前请备份，并阅读[共用 strongSwan 的凭据重载风险](docs/release.md)。

在电脑的终端或 Windows PowerShell 输入 `ssh root@192.168.1.1`，核对主机指纹后输入路由器管理员密码。先执行 `cat /etc/openwrt_release`、`uname -m` 和 `cat /tmp/sysinfo/board_name`。只有版本、目标和软件包架构都符合上表时才粘贴下面一行。报错中的 `/etc/openwrt_release` 是文件名，末尾不加句点。安装会联网下载依赖并重启 rpcd，请等到显示 `Installed 4.0.2-r7`。

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v4.0.2-r7/install.sh && echo 'c025bdd6bdc3ccaf1ec191ddd5d6a44aebca48d737c78e9fd709b11f0f1066ce  /tmp/ipsec-install.sh' | sha256sum -c - && sh /tmp/ipsec-install.sh
```

运行 `ubus list | grep '^ike[.]'`，确认有 `ike.setup`、`ike.manager` 和 `ike.compat`。重新登录 HTTPS LuCI，打开 **VPN → IPsec VPN 管理**。看不到入口时强制刷新。脚本核对固件与目标后按 ABI 选择压缩包并校验固定 SHA-256。APK 未由发行版官方签名。无法访问 GitHub 时见文末本地安装。

### 3. 为什么优先选 IKEv2

IKEv2 支持现代加密套件，例如 AES-GCM。本项目启用了 MOBIKE，支持它的手机在 Wi-Fi 和蜂窝网络之间切换时可保持隧道。每台设备有自己的证书，手机丢失时可以单独吊销，无需给全家更换共享密钥。Apple 和 Windows 有内置客户端，Android 可使用 strongSwan。

### 4. 在“初始化向导”中设置 VPN

<a href="docs/images/setup.jpg"><img src="docs/images/setup.jpg" width="560" alt="初始化向导 · Setup"></a>

_点击查看大图 · 已替换测试身份与日志_

**已有备份先恢复，不要新建 CA。** CA 是给设备签发证书的根证书。空实例点 **从备份恢复**，选备份文件，填恢复密钥，点 **预览恢复**，核对 CA 指纹、设备和吊销记录后确认。

全新安装的常见选择是只勾 **IKEv2**，选 **域名**，填自己的 DDNS 域名。检查访问范围和自动识别的接口后，点 **核对配置 → 确认应用**。

勾选 L2TP/IPsec 后，若系统默认 xl2tpd 占用 UDP 1701 或已开启自启，向导会检查是否可接管。确认没有其他 L2TP 业务后，点 **释放端口并继续初始化**。取消会保留表单。应用失败时程序尝试恢复原服务和自启状态，请留意回滚提示。也可在 **L2TP/Cisco IPsec管理 → 释放系统 L2TP 端口** 手动处理。看到 **初始化成功** 后点 **完成**。

| 向导选项 | 怎么填 |
|---|---|
| IKEv2、L2TP/IPsec、Cisco XAuth | 可独立启用或共存。只开后两种时不需要服务器证书。 |
| 地址类型、服务器地址 | 动态 IP 选 **域名**，只填 `vpn.example.com` 这样的主机名，不加 https、端口或路径。公网地址长期不变可选 **固定公网 IPv4**，填外部可达的公网 IP。两者选一。 |
| 允许访问互联网 | 让进入隧道的流量经家中宽带上网。即使关闭局域网，仍允许访问指定 DNS 的 TCP/UDP 53。 |
| 允许访问家庭局域网 | 允许访问路由器和所选内网接口可达的私有 IPv4 网络，例如 NAS。仅访问内网时请选择可达的内网 DNS。 |
| 高级设置 → 监听接口 | 接收 VPN 连接的本机接口，优先 WAN。动态 IP 选设备名，例如 `pppoe-wan`，拨号换址可自动跟随。固定本机 IPv4 也可选。 |
| 互联网出口、家庭局域网接口 | 主路由一般分别选 WAN 和 LAN。单网卡旁路由可以三项都选 `eth0`。插件按目标地址和出口区分权限并配置 NAT。未识别时手动选择。 |
| DNS | 下发给客户端的解析服务器。优先预填 WAN 的 IPv4 DNS，也可改为客户端可达的 DNS。已保存的值不会自动覆盖。 |
| IKEv2、L2TP、XAuth 地址池 | 给客户端分配的虚拟地址，默认依次为 `10.218.12.0/24`、`10.218.10.0/24`、`10.218.11.0/24`。保留默认即可，冲突时改成互不重叠的私有 /24，避开两端局域网及其他 VPN。 |
| PSK、新用户、密码 | 开启兼容协议时出现。首次启用按第 6 步填写。已设置的 PSK 留空保留，已有授权账号可不填新用户。 |

两项访问权限默认全开，三种协议共用。全部取消后只能建立隧道。私有网段指 `10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`。仅限制进入 VPN 的流量，不会修改客户端分流规则。DDNS 换 IP 不用换证；更换证书域名或固定 IP 时，点 **IKEv2 管理 → 服务器证书** 换发并更新客户端地址和远程标识。

#### 高级设置怎么选

普通家庭网络先保留默认值。下面的选项只影响 IKEv2，其他两种协议继续使用各自的地址池。

| 如果你想… | 在初始化向导中这样做 |
|---|---|
| 拨号换 IP 后继续使用 | 选择域名和 DDNS。展开高级设置，监听选 PPPoE 设备（如 `pppoe-wan`），不要选当前公网 IP。重新拨号后程序读取本机地址，忽略运营商的对端地址。换址时客户端可能要重连。 |
| 只分配一部分地址 | 例如地址池为 `10.218.12.0/24`，起始填 `10.218.12.10`，结束填 `10.218.12.50`，共 41 个地址。两个框都留空表示使用整个可用范围。不要填写 .0 和 .255。 |
| 让内网设备也能连接 | 额外本机 IPv4 填路由器固定的 LAN 地址。证书身份不变。若用域名，内网 DNS 也要解析到可访问的地址。 |
| 延续旧设备的连接参数 | 勾选“旧客户端兼容”。启用 UDP 封装，关闭 MOBIKE，增加 AES-128 提案，关闭 CHILD SA 主动换钥，生命周期 24 小时。仍严格检查吊销列表。新设备先用默认模式。 |
| 允许访问家中设备，同时限制路由器本机 | 保留家庭局域网权限，勾选“限制访问路由器本机服务”。保留下发的 DNS 和已配置的代理通道。 |
| 大网页卡顿，怀疑链路限制 | TCP MSS 默认 0，不调整。可测试 1280，允许 536–1460。该项只限制隧道内 TCP SYN，不能修复所有连接问题。 |

**已经使用 HomeProxy 的用户**可按下面步骤操作。没有安装 HomeProxy 时保持关闭即可。

1. 先在同一路由器确认 HomeProxy 能正常使用，代理模式为 Redirect TCP + TProxy UDP，监听范围包含 VPN 入口。在向导中同时允许互联网和家庭局域网，再勾选 HomeProxy。
2. 点击“读取配置”，核对 DNS、TCP、UDP 端口及 UDP mark。常见值依次为 5333、5331、5332、101（十六进制 0x65）。实际值以本机为准。插件只读取这四项，不会改动节点、订阅或分流策略。UDP 端口用于核对，流量由 HomeProxy 接管。
3. 下发的 DNS 已包含在转发范围中。只有客户端另用固定 DNS 时才添加额外 IPv4，最多 8 个，空格分隔。只处理传统 TCP/UDP 53，无法重定向加密 DNS。
4. 核对并应用。用手机关闭 Wi-Fi 后连接，分别打开直连及代理网站。若 DNS 失败，先检查 HomeProxy 是否运行及上游 DNS。修改代理端口后重新读取并保存。卸载 HomeProxy 前先关闭联动。

### 5. 给每台设备签发并安装 IKEv2 证书

<a href="docs/images/manager.jpg"><img src="docs/images/manager.jpg" width="560" alt="IKEv2 管理 · Devices and certificates"></a>

_点击查看大图 · 已替换测试身份与日志_

进入 **IKEv2 管理 → 新增设备**，填唯一名称，例如 `Phone-01`（字母或数字开头，可含连字符和下划线，最多 40 位）。有效期默认 12 个月，可选 1～120 个月且不能超过 CA 有效期。选设备格式，点 **签发并生成配置 → 下载加密配置**。

**立即保存弹窗中的导入密码，关闭后无法再查看。** 密码用于解锁这份文件，平时连接不用输入。同一文件再次导入仍用同一密码。忘记时在设备行点 **导出**，重新下载并保存新密码。不要点“续签”找回密码，续签会吊销旧证书。文件含私钥，请与密码分开传递，安装后妥善保管。

- **[iPhone / iPad](https://support.apple.com/102400)** 选 Apple，使用 Safari 下载或隔空投送 `.mobileconfig`。允许下载后打开 **设置 → 已下载描述文件**，或 **通用 → VPN 与设备管理**。核对来源，点安装。设备解锁码和证书导入密码按各自提示输入。安装后在 **设置 → VPN** 选择新连接并打开。
- **[macOS](https://support.apple.com/guide/mac-help/mh35474/mac)** 双击 `.mobileconfig`，进入 **系统设置 → 通用 → 设备管理**，打开已下载的描述文件，核对并安装。按提示输入导入密码及 Mac 管理员凭据。在 **系统设置 → VPN** 打开连接。
- **[Android](https://docs.strongswan.org/docs/latest/os/androidVpnClientProfiles.html)** 安装 **strongSwan VPN Client**。下载 `.sswan`，在应用菜单选 **Import VPN profile**，选择文件。按提示导入用户证书、输入导入密码并选中该证书，保存。点击配置，允许系统创建 VPN 连接。
- **[Windows 10/11](https://docs.strongswan.org/docs/latest/interop/windowsClients.html)** 下载 `.p12`。双击或在 `certlm.msc` 中导入，选择 **本地计算机**，输入导入密码，自动选择存储位置。确认设备证书带私钥且在 **个人 → 证书** 中。检查 **受信任的根证书颁发机构** 中的 CA；如缺少，从设备证书的“证书路径”查看根证书，导出为 DER 格式 `.cer`，核对 `Get-FileHash .\ca.cer -Algorithm SHA256` 与 LuCI 的 **CA SHA-256** 一致后，仅将该根证书导入本地计算机的受信任根。不要把客户端私钥文件导入根目录。

Windows 在管理员 PowerShell 运行以下两行，将 `vpn.example.com` 换成第 4 步的地址。第一行创建连接，第二行设置与本项目匹配的算法。已有同名连接请先改用其他名称，两行保持一致。然后打开 **设置 → 网络和 Internet → VPN → Home-IKEv2 → 连接**。[微软命令说明](https://learn.microsoft.com/en-us/powershell/module/vpnclient/set-vpnconnectionipsecconfiguration)

```powershell
Add-VpnConnection -Name "Home-IKEv2" -ServerAddress "vpn.example.com" -TunnelType Ikev2 -AuthenticationMethod MachineCertificate -EncryptionLevel Required
Set-VpnConnectionIPsecConfiguration -ConnectionName "Home-IKEv2" -EncryptionMethod AES256 -IntegrityCheckMethod SHA256 -DHGroup Group14 -CipherTransformConstants AES256 -AuthenticationTransformConstants SHA256128 -PfsGroup None -Force
```

**检查是否成功**。手机关掉 Wi-Fi，使用蜂窝网络连接。看 **IKEv2 管理 → 在线设备** 是否出现设备、隧道地址和双向流量。按所选权限访问网页或家庭 NAS。仅在家中测通不能证明公网转发已生效。

### 6. 按需启用 L2TP/IPsec 或 Cisco IPsec

<a href="docs/images/compat.jpg"><img src="docs/images/compat.jpg" width="560" alt="L2TP/Cisco IPsec 管理 · Accounts and sessions"></a>

_点击查看大图 · 已替换测试身份与日志_

适合仍支持 IKEv1 的旧设备或 DDNS 暂时失效时用公网 IP 连接。两种协议共用一个预共享密钥（PSK），每位用户另有自己的用户名和密码。新系统可能不再提供这两种类型。

1. **首次启用**。在初始化向导勾选所需协议，点 **生成** 创建 PSK，填写新用户名，再单独生成用户密码。两项都先保存，提交后不会回显。新用户获得本次勾选的兼容协议权限。核对后确认应用。
2. **单独管理**。在 **L2TP/Cisco IPsec管理 → 用户与协议权限 → 新增用户** 添加账号，分别勾选 L2TP、XAuth。再到 **连接设置** 勾选要启用的协议，核对共用监听、DNS、两个池和 PSK，点 **应用连接设置**。每个启用的协议至少留一名授权用户。手填 PSK 为 24～96 位，密码为 12～96 位，可用英文字母、数字和 `_+@%.,:!=-`。用户名 1～40 位，英文字母或数字开头，可含 `_.-`。
3. **客户端添加 VPN**。名称自定，服务器填域名或当前公网 IPv4。DDNS 不通时直接填公网 IP，地址变化后手动更新。按下表填好，保存、连接，再到 **在线设备** 检查。

| 客户端类型 | 客户端填写方法 |
|---|---|
| L2TP/IPsec | 选“使用预共享密钥的 L2TP/IPsec”。共享密钥填 PSK，账号和密码填个人凭据，PPP 认证用 MS-CHAPv2。Windows 可从“设置 → 网络和 Internet → VPN → 添加 VPN”进入，提供商选 Windows 内置。 |
| Cisco IPsec | 选 Cisco IPsec 或 IPsec XAuth PSK，使用 IKEv1 主模式。帐户和密码填个人凭据，共享密钥填 PSK，组名留空。仅支持激进模式的客户端不兼容。 |

编辑用户可重置密码或调整权限。两项都取消即可停用；先关闭协议再移除其最后一名授权用户。改密或收回权限可能断开对应协议的所有连接，轮换 PSK 会影响两种协议。仅在确认没有其他 L2TP 业务时释放系统 xl2tpd 端口。

### 7. 日常管理与恢复

全量加密备份包含新增 IKEv2 参数和 HomeProxy 联动设置。HomeProxy 本身、外部规则、节点及订阅需另行备份。恢复时先准备同名接口、本机地址及匹配的 HomeProxy 配置，再在空实例上传备份。

- **在线设备** 每 5 秒刷新。点 **断开 → 确认断开** 只结束所选会话，设备可自动重连。设备丢失时应吊销证书或禁用账号，再断开会话。IKEv2 首次等待流量或探测期间的“待确认”不计入在线。突然断网需等待超时。流量按客户端方向统计，重连或重建隧道时可能归零。
- **日志** 在 IKEv2 管理查看证书、CRL 和连接记录，在 L2TP/Cisco IPsec管理展开“近期认证与配置日志”查看最近 30 条匹配记录。`result=failed` 表示失败。重启或日志轮转可能清空记录。CRL 每 6 小时检查，剩余不足两天时自动续期。
- **备份** 在初始化向导选“全量加密备份”，将 `ipsec-manager.enc` 与恢复密钥分开离线保管，密钥丢失无法找回。AES-256-GCM 归档包含三种协议设置、网络权限、证书及可用私钥、吊销记录、PSK 和账号权限，不含系统日志、外部防火墙及其他服务。仅向可信管理员开放本机目录和快照。
- **恢复** 先停用旧端的签发操作，用最新备份（最大 16 MiB），目标端须为空且具备原网络接口。按第 4 步恢复。
- **卸载** 先备份，再在路由器运行 `sh /tmp/ipsec-install.sh remove`。若重启后脚本消失，先单独执行第 2 步中最后一个 `&&` 前的下载与校验命令。卸载会清理受管规则，保留 `/etc/ike-manager` 中的敏感数据，重装会复用。标准包卸载也会触发清理钩子。

## English guide

For a first installation, follow steps 1–5. Use step 6 only for clients that need a shared secret and account.

### 1. Prepare OpenWrt and sign in over HTTPS

- Use only the firmware versions and targets listed above. You need LuCI, apk, fw4, procd, root access, at least 64 MiB free system space, correct time and accessible package feeds matching your kernel. This script does not support opkg-only firmware.
- Connect from a trusted LAN. Replace `192.168.1.1` below with your router's management address. Back up the router under **System → Backup / Flash Firmware**. Check existing strongSwan and xl2tpd installations for conflicts.
- Remote access requires a reachable public IPv4. For a changing address, configure dynamic DNS (DDNS) first. Behind upstream NAT, reserve a LAN address for the VPN router and forward **UDP 500 and 4500** to it. Native ESP also needs IP protocol 50. Keep UDP 1701 and LuCI off the public Internet. Carrier-grade NAT may prevent incoming connections.

**The VPN pages are view-only over HTTP.** Try `https://192.168.1.1/`. If it works, skip to item 3.

1. If HTTPS is unavailable, use LuCI on your LAN. Go to **System → Software → Update lists**, find `luci-ssl` and install it if missing. Retry HTTPS. If needed, restart `uhttpd` under **System → Startup**. This briefly interrupts web access.
2. Check for a custom HTTPS port. With `luci-app-uhttpd` installed, check the HTTPS listener under **Services → uHTTPd**. Include the actual port in the URL, for example `https://192.168.1.1:8443/`. Verify the router address and certificate fingerprint before accepting a self-signed certificate.
3. **After HTTPS login works**, go to **System → Administration → HTTP(S) Access**, enable **Redirect to HTTPS** and click **Save & Apply**. This redirect is optional. If the option is missing, use the HTTPS URL directly. [OpenWrt HTTPS notes](https://lists.openwrt.org/pipermail/openwrt-announce/2021-September/000021.html)

### 2. Install or upgrade

> For fresh installs or upgrades from 4.0.0-r1 or r2. Back up first. When a managed CA changes or is removed, reloading credentials can drop VICI-only credentials from other services.

Open Terminal or Windows PowerShell and run `ssh root@192.168.1.1`. Verify the host fingerprint, then enter the router administrator password. Run `cat /etc/openwrt_release`, `uname -m` and `cat /tmp/sysinfo/board_name`. Paste the following line only for an exact match in the release table. The script downloads dependencies and restarts rpcd. Wait for `Installed 4.0.2-r7`.

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v4.0.2-r7/install.sh && echo 'c025bdd6bdc3ccaf1ec191ddd5d6a44aebca48d737c78e9fd709b11f0f1066ce  /tmp/ipsec-install.sh' | sha256sum -c - && sh /tmp/ipsec-install.sh
```

Sign in again over HTTPS and open **VPN → IPsec VPN 管理**. Hard-refresh if needed. The installer verifies a pinned SHA-256 for the ABI-specific archive. The packages lack distribution signatures. See local installation below for offline transfer.

### 3. Start with IKEv2

IKEv2 supports modern encryption suites such as AES-GCM. MOBIKE lets supported phones keep their tunnel when switching between Wi-Fi and cellular. Each device gets a certificate, so you can revoke a lost device without changing a shared secret for everyone. Apple and Windows have built-in clients. Android can use strongSwan.

### 4. Run Setup (初始化向导)

<a href="docs/images/setup.jpg"><img src="docs/images/setup.jpg" width="560" alt="初始化向导 · Setup"></a>

_Click to enlarge · Demo identities and abbreviated logs_

**Restore before creating a new certificate authority (CA).** On an empty installation choose **Restore backup**, select the archive, enter its recovery key, then **Preview**. Check the CA fingerprint, devices and revocations before confirming.

For a typical new setup, leave only **IKEv2** enabled, select **Domain** and enter your DDNS hostname. Check access and detected interfaces, then click **Review → Apply**.

When L2TP/IPsec is selected, review any prompt to take over the idle system xl2tpd service. Confirm only if no other L2TP service needs it. Cancel keeps your input. On failure the wizard attempts to restore the previous service and startup state. Check the rollback message. Manual release remains on the L2TP/Cisco tab. After **初始化成功** (setup complete), click **完成** (Done).

| Option | What to choose |
|---|---|
| IKEv2, L2TP/IPsec, Cisco XAuth | Enable separately or together. The two legacy protocols do not require a server certificate. |
| Address type and server address | For dynamic IP use **Domain**, e.g. `vpn.example.com`, without scheme, port or path. For a permanent address select **Static public IPv4** and enter the public IP reachable from outside. Choose one identity. |
| Internet | Allow tunneled traffic to use your home Internet connection. With LAN off the designated DNS resolver remains reachable on TCP/UDP 53. |
| Home LAN | Allow access to the router and private IPv4 networks reachable through the LAN device, such as a home NAS. Use a reachable local resolver for LAN-only access. |
| Advanced → Listen | The local interface receiving connections, usually WAN. A device name such as `pppoe-wan` follows address changes. You can also select a fixed local IPv4. |
| Internet interface and LAN interface | Usually WAN and LAN respectively. Single-NIC gateways can use the same device, e.g. `eth0`, for all three selectors. The plugin checks destination and output interface and applies NAT. Select manually if detection fails. |
| DNS | IPv4 resolver sent to clients. Prefilled from WAN when available. You can override it. Saved values are preserved. |
| IKEv2, L2TP and XAuth pools | Virtual client addresses. Defaults are `10.218.12.0/24`, `10.218.10.0/24` and `10.218.11.0/24` respectively. Use distinct private /24 networks that do not overlap either LAN or other VPNs. |
| PSK, new user and password | Shown for legacy protocols. See step 6. Leave an existing PSK blank to keep it. No new user is needed if authorized users already exist. |

Both access options default to on and apply to all three protocols. With both off, only the tunnel can connect. Private networks are `10.0.0.0/8`, `172.16.0.0/12` and `192.168.0.0/16`. These rules govern tunneled traffic and do not change client split routing. DDNS address changes require no new certificate. To change the identity, use **IKEv2 管理 → 服务器证书** and update the client address and remote ID.

#### Choosing advanced settings

Start with the defaults. These options apply to IKEv2. L2TP and XAuth retain separate pools.

| Goal | What to enter |
|---|---|
| Follow a changing PPPoE address | Use a DDNS hostname. Select the device, e.g. `pppoe-wan`, instead of the current WAN IP. Rebinding uses the local address and ignores the ISP peer. Reconnect after a change if needed. |
| Allocate part of a pool | Within `10.218.12.0/24`, enter `10.218.12.10` through `10.218.12.50` for 41 addresses. Leave both blank for the full usable range. Exclude .0 and .255. |
| Accept connections on the LAN too | Enter the router's fixed LAN IPv4 under Also listen on. Keep the same certificate identity and ensure local DNS resolves to a reachable address. |
| Retain older client behavior | Legacy clients forces UDP encapsulation, disables MOBIKE, adds AES-128 proposals and sets a 24-hour CHILD SA lifetime without initiating rekey. Strict revocation checks remain enabled. Leave off for new deployments. |
| Reach LAN devices while limiting local services | Enable LAN access and Restrict router services. DNS and configured proxy traffic remain available. |
| Test for TCP path issues | Leave MSS at 0 unless needed. Try 1280 for stalled pages. The range is 536–1460 and the clamp applies to TCP SYN packets only. |

**Optional HomeProxy integration**

1. Check that HomeProxy works on this router in Redirect TCP + TProxy UDP mode and covers VPN ingress. Enable both Internet and LAN access, then select HomeProxy. Leave off if absent.
2. Click Read HomeProxy and check the DNS, TCP, UDP ports and UDP mark. Common values are 5333, 5331, 5332 and 101 (0x65). The manager reads only those four settings. HomeProxy handles UDP interception. Nodes, subscriptions and routing policies are untouched.
3. The advertised DNS is included. Add up to eight space-separated resolver IPv4 addresses only if clients use other fixed resolvers. This handles TCP/UDP port 53, not encrypted DNS.
4. Review and apply. Test direct and proxied sites over cellular. For DNS failures check HomeProxy and its upstream resolver. Re-read and save after port changes. Disable integration before removing HomeProxy.

### 5. Issue and install one IKEv2 certificate per device

<a href="docs/images/manager.jpg"><img src="docs/images/manager.jpg" width="560" alt="IKEv2 管理 · Devices and certificates"></a>

_Click to enlarge · Demo identities and abbreviated logs_

Open **IKEv2 管理 → 新增设备** (Add device). Enter a unique name such as `Phone-01`. Use up to 40 ASCII letters, digits, hyphens or underscores, starting with a letter or digit. Choose a lifetime of 1–120 months (default 12), within the CA lifetime. Select the format and click **签发并生成配置** (Issue), then **下载加密配置** (Download).

**Save the import password immediately. It is displayed only once.** It unlocks that file, including on a later import. You do not enter it at every connection. If lost, click **导出** (Export) for the device and save the new file and password. **续签** (Renew) revokes the old certificate. The file contains a private key. Transfer it separately from the password and keep it secure.

- **[iPhone or iPad](https://support.apple.com/102400)**. Choose Apple. Download the `.mobileconfig` in Safari or use AirDrop. Allow the download. Open **Settings → Profile Downloaded** or **General → VPN & Device Management**. Verify the source, tap Install and enter the device passcode and import password at their respective prompts. Select the new connection in **Settings → VPN**.
- **[macOS](https://support.apple.com/guide/mac-help/mh35474/mac)**. Double-click the `.mobileconfig`. Open **System Settings → General → Device Management**, review the downloaded profile and install it. Enter the import password and Mac administrator credentials when requested. Connect in **System Settings → VPN**.
- **[Android](https://docs.strongswan.org/docs/latest/os/androidVpnClientProfiles.html)**. Install **strongSwan VPN Client**. Download the `.sswan` file, choose **Import VPN profile** in the app and select the file. Import the user certificate, enter the import password and select the certificate when prompted. Save, tap the profile and approve the VPN permission.
- **[Windows 10/11](https://docs.strongswan.org/docs/latest/interop/windowsClients.html)**. Download the `.p12`. Double-click it or use `certlm.msc`. Select **Local Machine**, enter the import password and let Windows select the stores. Verify that **Personal → Certificates** contains the device certificate with its private key. Check **Trusted Root Certification Authorities** for your CA. If missing, open the root from the device certificate's certification path and export it in DER format as `ca.cer`. Compare `Get-FileHash .\ca.cer -Algorithm SHA256` with **CA SHA-256** in LuCI. Import only the verified CA into the local machine's trusted roots. Never put the client private key there.

For Windows, open PowerShell as administrator and replace `vpn.example.com` with your step 4 address. Use a unique connection name in both commands. The first creates the connection and the second matches the server algorithms. Open **Settings → Network & Internet → VPN → Home-IKEv2 → Connect**. [Microsoft command reference](https://learn.microsoft.com/en-us/powershell/module/vpnclient/set-vpnconnectionipsecconfiguration)

```powershell
Add-VpnConnection -Name "Home-IKEv2" -ServerAddress "vpn.example.com" -TunnelType Ikev2 -AuthenticationMethod MachineCertificate -EncryptionLevel Required
Set-VpnConnectionIPsecConfiguration -ConnectionName "Home-IKEv2" -EncryptionMethod AES256 -IntegrityCheckMethod SHA256 -DHGroup Group14 -CipherTransformConstants AES256 -AuthenticationTransformConstants SHA256128 -PfsGroup None -Force
```

**Verify from outside.** Turn off Wi-Fi on a phone and connect over cellular. Look for the device, virtual address and traffic in both directions under **IKEv2 管理 → 在线设备**. Test a website or your NAS according to the allowed access. A LAN-only test cannot verify upstream forwarding.

### 6. Optional L2TP/IPsec or Cisco IPsec

<a href="docs/images/compat.jpg"><img src="docs/images/compat.jpg" width="560" alt="L2TP/Cisco IPsec 管理 · Accounts and sessions"></a>

_Click to enlarge · Demo identities and abbreviated logs_

Use for older IKEv1 devices or to connect by current public IP during a DDNS outage. Both protocols share one pre-shared key (PSK). Each user also needs their own username and password. Some newer systems no longer offer these VPN types.

1. **First setup**. Select the protocols in Setup. Generate a PSK, enter a new username and separately generate the user's password. Save both secrets before applying. They will not be displayed later. The new account gets the selected legacy protocols. Review and apply.
2. **Manage accounts**. Open **L2TP/Cisco IPsec管理 → 用户与协议权限 → 新增用户**. Grant L2TP and XAuth separately. Under **连接设置** enable the desired protocols, check listener, DNS, pools and PSK, then click **应用连接设置**. Keep at least one authorized user per enabled protocol. Manual PSKs require 24–96 characters and passwords 12–96. Use ASCII letters, digits or `_+@%.,:!=-`. Usernames allow 1–40 ASCII letters, digits and `_.-` and must start with a letter or digit.
3. **Add a VPN on the device**. Pick a display name. Enter the hostname or current public IPv4. If DDNS fails, use the IP directly and update it when it changes. Save, connect and check **在线设备**.

| VPN type | Client settings |
|---|---|
| L2TP/IPsec | Select L2TP/IPsec with pre-shared key. Enter the PSK and personal credentials. Use MS-CHAPv2 for PPP. On Windows use Settings → Network & Internet → VPN → Add VPN and choose Windows (built-in). |
| Cisco IPsec | Choose Cisco IPsec or IPsec XAuth PSK with IKEv1 Main Mode. Enter personal credentials and the PSK. Leave the group name blank. Aggressive-only clients are unsupported. |

Edit a user to reset the password or change permissions. Clear both permissions to disable the user. Disable a protocol before removing its last user. Password resets and permission removal may disconnect all sessions of the affected protocol. PSK rotation affects both. Release the stock xl2tpd port only after confirming there is no other L2TP service.

### 7. Sessions, logs and recovery

Full encrypted backups include the new IKEv2 and integration settings. Back up HomeProxy, custom rules, nodes and subscriptions separately. Prepare matching interfaces, local addresses and HomeProxy settings before restoring to an empty instance.

- **在线设备** refreshes every five seconds. **断开 → 确认断开** ends the selected session. Clients may reconnect. For a lost device, revoke its certificate or disable its account and disconnect it. Pending IKEv2 sessions awaiting traffic or a liveness response are excluded from the online count. Abrupt link failures require timeouts. Counters use the client perspective and may reset on reconnect or rekey.
- **Logs**. IKEv2 管理 shows certificate, CRL and connection events. Expand **近期认证与配置日志** under **L2TP/Cisco IPsec管理** for the last 30 matching entries. Look for `result=failed`. Reboots and log rotation may clear events. CRLs are checked every six hours and renewed within two days of expiry.
- **Backup**. In Setup choose **Backup all**. Store `ipsec-manager.enc` and its recovery key separately offline. Lost keys cannot be recovered. The AES-256-GCM archive includes managed protocol settings, access policies, certificates, available private keys, revocations, PSK and accounts. It excludes system logs, external firewall settings and other services. Limit access to files and snapshots to trusted administrators.
- **Restore**. Stop issuing on the old server. Use the latest archive (16 MiB maximum) on an empty installation with matching network devices. Follow step 4.
- **Remove**. Back up first. Run `sh /tmp/ipsec-install.sh remove` on the router. If the script disappeared after a reboot, rerun the download and verification steps before the final `&&` in step 2. Removal cleans up managed rules but retains sensitive state in `/etc/ike-manager` for reinstallation. Package removal also runs cleanup hooks.

## 本地安装与诊断 / Local install and diagnostics

参照[分步安装指南](docs/v4-x86-install.md)上传固件对应的压缩包。下列命令用于本机诊断，分享结果前请遮盖敏感信息。

Follow the [local installation guide](docs/v4-x86-install.md) for the ABI-specific archive. Redact private data before sharing diagnostics.

```sh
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

使用对应 Linux SDK 编译两个软件包。参阅[构建指南](docs/v4-packaging.md)。

Build both packages using the matching Linux SDK. See the [build guide](docs/v4-packaging.md).

应用配置会重载 fw4 和 swanctl，请持久化自定义规则。保留名称 im-v2、im-l2tp、im-xauth 和 reqid 27101–27103。旧协议含 SHA-1、MODP 1024 兼容提案，按需启用。隔离环境已用 strongSwan 客户端验证，尚未覆盖真实公网和所有厂商客户端。

Configuration reloads fw4 and swanctl. Persist custom rules and reserve im-v2, im-l2tp, im-xauth and reqids 27101–27103. Legacy proposals include SHA-1 and MODP 1024. Enable only when needed. Isolated strongSwan clients were used for integration testing. Public Internet paths and vendor clients require separate validation.

Inspired by [setup-ipsec-vpn](https://github.com/hwdsl2/setup-ipsec-vpn). Built for OpenWrt with strongSwan, xl2tpd and pppd.
