[English](README.md) | **简体中文**

# OpenWrt IPsec VPN Manager

[![最新版本](https://img.shields.io/github/v/release/lisiimage/openwrt-ipsec-vpn-manager?label=release)](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/latest) [![累计下载](https://img.shields.io/github/downloads/lisiimage/openwrt-ipsec-vpn-manager/total?color=168453)](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases) [![MIT](https://img.shields.io/badge/license-MIT-8250df)](LICENSE)

一台 OpenWrt 路由器就能搭建 IPsec VPN，无需额外服务器。出门在外也能连回家，访问 NAS 和其他内网设备。

iPhone、iPad、Mac 和 Windows 10/11 无需安装任何第三方软件。Android 11 及以上设备能否免装，取决于系统是否提供 [IKEv2 证书连接选项](#clients)。

[项目优势](#intro) · [支持范围](#support) · [安装与连接](#install) · [可选协议](#legacy) · [日常维护](#manage) · [观看演示 ▷](#demo)

<a name="demo"></a>

<table align="center"><tr><td width="540">

https://github.com/user-attachments/assets/5f99d056-407b-4624-acb1-d859c2946fb6

</td></tr></table>

<a name="intro"></a>

## 1. 开发目的与项目优势

### 1.1 开发目的

在 LuCI 图形界面填好服务器地址，按提示确认，一键完成 VPN 初始化，无需手动配置复杂参数。

### 1.2 为什么首选 IKEv2

- **安全性**　支持 AES-GCM，每台设备使用独立证书。
- **连接效率**　常规握手只需两轮请求与响应。
- **切换网络**　手机从 Wi-Fi 切到移动网络时，兼容设备可保持 VPN 连接。旧设备兼容模式下需重连。
- **免装软件**　iPhone、iPad、Mac 和 Windows 10/11 无需安装任何第三方软件。

**抗量子保护**　IKEv2 可通过[协议扩展](https://www.rfc-editor.org/rfc/rfc9370.html)引入抗量子密钥交换。本版尚未启用这项保护。

| 本插件中的配置 | IKEv2/IPsec | L2TP/IPsec | Cisco IPsec（XAuth） |
| --- | --- | --- | --- |
| 适用场景 | **首选，日常远程访问** | 旧设备要求 L2TP | 客户端要求 XAuth |
| 密钥协商 | IKEv2 | IKEv1 | IKEv1 主模式 |
| 认证方式 | 设备证书 | 共享密钥＋账号密码 | 共享密钥＋账号密码 |
| 切换网络 | 兼容设备可保持连接 | 通常需重连 | 通常需重连 |
| 撤销访问 | 吊销单台设备证书 | 取消账号的 L2TP 权限 | 取消账号的 XAuth 权限 |

### 1.3 项目优势

- **图形化设置**　在网页上勾选需要的功能，点「确认应用」即可。
- **Apple 设备免装客户端**　macOS、iPadOS 和 iOS 导入描述文件即可连接。
- **逐台管理**　手机丢失时，单独吊销其证书，其他设备仍可使用。
- **访问控制**　可选择让大家通过 VPN 上网、访问家中设备，或两者都允许。所有人共用这套设置。
- **无需额外服务器**　一台 OpenWrt 路由器即可运行 VPN、管理证书和账号、生成加密备份。
- **代理联动**　同时允许互联网与局域网访问后，可在高级设置中联动同机 HomeProxy。

<a name="support"></a>

## 2. 支持范围与环境要求

### 2.1 硬件平台与 OpenWrt 版本

支持 **OpenWrt 25.12 系列**和 **ImmortalWrt 25.12 系列**。请至少预留 **68 MB** 系统存储空间。

安装脚本按 CPU 架构和软件包架构（ABI）自动选包，不限制品牌和型号。下表两列需在同一行匹配。

| CPU 架构（uname -m） | 软件包架构（DISTRIB_ARCH） |
| --- | --- |
| x86_64 | x86_64 |
| mips | mipsel_24kc |
| armv7l | arm_cortex-a15_neon-vfpv4 |
| aarch64 | aarch64_generic |
| aarch64 | aarch64_cortex-a72 |

x86_64 已完成多版本 IKEv2 连通性测试，其他架构尚未逐版本实测。[查看测试范围](docs/v4-release-test-results.md)

### 2.2 网络环境与接入要求

| 家庭网络 | 从外网连接的条件 |
| --- | --- |
| 固定公网 IPv4 | 直接使用公网地址或域名。 |
| 动态公网 IPv4 | 建议用 DDNS 将域名指向当前公网地址。 |
| OpenWrt 路由器接在内网，由光猫或上级路由器拨号上网 | 上级有公网 IPv4 时，固定 VPN 路由器的内网地址并转发 UDP 500、4500。 |
| 运营商共享地址（CGNAT） | 无入站映射时无法直接连入，DDNS 也无法解决。 |

使用原生 ESP 时还需放行 IP 协议 50。请勿向公网开放 LuCI 或 UDP 1701。

### 2.3 IPv4 支持与 IPv6 限制

当前外网接入需要公网可达的 IPv4。双栈环境请使用 IPv4，暂不支持纯 IPv6 接入，未来可能增加 IPv6 支持。

<a name="install"></a>

## 3. 安装与首次连接

### 3.1 启用 OpenWrt HTTPS 访问

用 `https://` 打开你的路由器管理界面。OpenWrt 默认地址为 `https://192.168.1.1`。若打不开，在 LuCI「系统 → 软件包」更新列表并安装 `luci-ssl`，核对证书指纹后登录。

为保护账号和证书信息，通过 HTTP 登录 OpenWrt 时，你只能查看插件界面。要修改 VPN 配置，请使用 HTTPS 登录。

### 3.2 安装插件

先在「系统 → 备份与升级」备份系统，校准时间。已有 strongSwan 或 xl2tpd 服务时，请先检查[配置冲突与升级限制](docs/release.md)。

**安装前检查**　在电脑终端执行 `ssh root@192.168.1.1`，核对主机指纹后登录。运行以下命令，对照第 2.1 节核对固件版本（DISTRIB_RELEASE）、CPU 架构（uname -m）和软件包架构（DISTRIB_ARCH）。

```sh
cat /etc/openwrt_release
uname -m
```

**方式一 · 一键安装**　登录路由器后，执行以下命令下载并校验安装脚本。

```sh
(set -e; f=$(mktemp /tmp/ike.XXXXXX); trap 'rm -f "$f"' EXIT; wget -T 15 -O "$f" https://gitlab.com/lisiimage/ikevpn/-/raw/main/install.sh && echo "33732bbd489a466c2765fe54a3698cf9b68548383283a6b8b918d2b63a561c0b  $f" | sha256sum -c - && sh "$f")
```

推荐保留上面的固定摘要。引导脚本用 usign 验证安装器签名，再按 GitLab、GitHub 顺序下载同一正式包。只检查环境、校验文件和模拟依赖解析时，在最后的 `sh "$f"` 后加 ` check`。模拟使用现有 APK 索引，缺少索引时可能失败。检查和安装会向 api.ipify.org 或 ipv4.icanhazip.com 查询出口 IPv4，可能受代理影响。在命令前执行 `export IKE_SKIP_IP=1` 可跳过外部查询。分享日志前请遮盖 IP。

<details>
<summary>固定短入口与 GitHub 备用命令</summary>

短命令信任首次 HTTPS 下载，没有对引导脚本固定摘要。建议优先用上面的校验命令。

```sh
wget -T 15 -O /tmp/ike.sh https://gitlab.com/lisiimage/ikevpn/-/raw/main/install.sh && sh /tmp/ike.sh
```

GitLab 入口不可达或缺少 usign 时，可直接校验 GitHub 上的安装器。若校验失败，请刷新本页或使用本地包，不要跳过校验。

```sh
(set -e; f=$(mktemp /tmp/ike.XXXXXX); trap 'rm -f "$f"' EXIT; wget -T 15 -O "$f" https://raw.githubusercontent.com/lisiimage/openwrt-ipsec-vpn-manager/main/install.sh && echo "8e4e485b3a5a688630462aa9687c6874040122e307feb38cd3167b40d6e5e8fc  $f" | sha256sum -c - && sh "$f")
```

</details>

**方式二 · 上传安装包并运行本地脚本**

1. 按 DISTRIB_ARCH 从[发布页](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v4.0.2-r7)下载对应的 .tar.gz 安装包，核对文件校验值。
2. 用 SCP 将压缩包上传到路由器，保存为 `/tmp/ike4.tar.gz`。
3. 通过 SSH 登录路由器，解压并校验包内文件。校验通过后运行随包的 `install-v4.sh`。

<details>
<summary>查看下载链接、校验方法和完整命令</summary>

从[发布页](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v4.0.2-r7)下载对应架构的压缩包，按[安装指南](docs/v4-x86-install.md)核对 SHA-256。APK 未经发行版签名，安装依赖仍可能需要联网。

在电脑上传压缩包并登录路由器。以下以 x86_64 为例，请替换文件名和地址。

```sh
scp -O ikev2-manager-4.0.2-r7-x86_64.tar.gz root@192.168.1.1:/tmp/ike4.tar.gz
ssh root@192.168.1.1
```

在路由器中执行

```sh
mkdir -m 700 /tmp/ike4 && cd /tmp/ike4 &&
tar -xzf /tmp/ike4.tar.gz &&
sha256sum -c SHA256SUMS &&
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)"
```

</details>

看到 `Installed 4.0.2-r7` 后重新登录 LuCI，打开「VPN → IPsec VPN 管理」。

### 3.3 使用初始化向导配置 VPN

> 迁移或重装时，已有备份请先[从备份恢复](#restore)，避免新建根证书（CA）。

1. 首次安装只勾选 **IKEv2**。
2. 填写 DDNS 域名，如 `vpn.example.com`，不加协议或路径。固定公网 IPv4 可直接填写地址。
3. 检查互联网出口、家庭局域网接口及访问权限，确保 VPN 地址池与两端局域网不重叠。
4. 点击「核对配置 → 确认应用」，初始化成功后点「完成」。

<table align="center"><tr><td width="490">

https://github.com/user-attachments/assets/c0ccad20-81e8-44f2-aaec-6a5fafd2e9b6

</td></tr></table>

<sub>操作演示使用模拟数据。</sub>

### 3.4 为每台设备签发 IKEv2 证书

> [!IMPORTANT]
> 在 LuCI 中打开 **「IKEv2 管理」**，点击 **「新增设备」**。

填写唯一名称，如 `Phone-01`，按[下表](#clients)选择设备类型，点击「签发证书并生成配置文件 → 下载加密配置文件」。

> **导入密码只显示一次，请立即保存。** 以后重新安装同一份配置仍需这个密码，日常连接无需输入。配置含私钥，请与密码分开传递。忘记密码时重新「导出」，「续签」会吊销旧证书。

<table align="center"><tr><td width="490">

https://github.com/user-attachments/assets/9667de2a-93e9-4883-9120-e32dde8f81f7

</td></tr></table>

<sub>操作演示使用模拟数据。</sub>

<a name="clients"></a>

### 3.5 各平台客户端配置

签发证书时，按要连接 VPN 的设备选择对应格式。

| 设备 | 在「新增设备」中选择 |
| --- | --- |
| iPhone、iPad、Mac | Apple · .mobileconfig |
| Windows 10/11 | Windows · .p12 |
| Android（strongSwan） | Android strongSwan · .sswan |

- **iOS / iPadOS**　使用 Safari 下载或隔空投送 `.mobileconfig`，在「设置 → 已下载描述文件」中核对并安装，然后打开 VPN。
- **macOS**　双击描述文件，在「系统设置 → 通用 → 设备管理」中安装，再前往「VPN」连接。
- **Android**[Android 11 起](https://source.android.com/docs/core/ota/modular-system/ipsec)，部分机型可在系统 VPN 设置中选择 IKEv2/IPSec RSA，手动导入兼容证书。插件导出的 `.sswan` 文件需在 [strongSwan VPN Client](https://docs.strongswan.org/docs/latest/os/androidVpnClientProfiles.html) 中打开。选择 Import VPN profile 并按提示导入证书。

<details>
<summary>Windows 10 / 11 · 导入证书与 PowerShell 命令</summary>

将 .p12 导入「本地计算机 → 个人」，确认设备证书包含私钥。若缺少根证书，先从证书路径导出 DER 格式的根证书并核对 SHA-256 与 LuCI 的 CA 指纹。仅将已核实的根证书导入「受信任的根证书颁发机构」。

将示例域名换成服务器地址，在管理员 PowerShell 中执行，再从「设置 → 网络和 Internet → VPN」连接。

```powershell
Add-VpnConnection -Name "Home-IKEv2" -ServerAddress "vpn.example.com" -TunnelType Ikev2 -AuthenticationMethod MachineCertificate -EncryptionLevel Required
Set-VpnConnectionIPsecConfiguration -ConnectionName "Home-IKEv2" -EncryptionMethod AES256 -IntegrityCheckMethod SHA256 -DHGroup Group14 -CipherTransformConstants AES256 -AuthenticationTransformConstants SHA256128 -PfsGroup None -Force
```

</details>

### 3.6 验证 VPN 连接

手机关闭 Wi-Fi，使用蜂窝网络连接 VPN。在 LuCI「在线设备」确认会话，再按已开放的权限测试家庭 NAS 和互联网访问。

<a name="legacy"></a>

## 4. 可选协议与客户端配置

### 4.1 适用场景与安全限制

推荐优先使用 IKEv2。如果你的设备不支持 IKEv2，可根据设备支持的 VPN 类型，选择启用 L2TP/IPsec 或 Cisco IPsec。

两种协议使用 IKEv1，兼容配置包含 SHA-1 和 MODP 1024，且共用预共享密钥（PSK）。更换密钥时两类客户端都要更新。

首次启用可在向导中勾选所需协议，生成并分别保存 PSK 和用户密码。后续在「L2TP/Cisco IPsec 管理 → 用户与协议权限」授权，再到「连接设置」启用并应用。客户端填写域名或公网 IPv4、PSK、账号和密码。

### 4.2 L2TP/IPsec

Windows 在「设置 → 网络和 Internet → VPN → 添加 VPN」选择使用预共享密钥的 L2TP/IPsec，PPP 认证选 MS-CHAPv2。若向导提示 UDP 1701 被占用，确认没有其他 L2TP 业务后再释放端口。

### 4.3 Cisco IPsec（XAuth）

选择 Cisco IPsec 或 IPsec XAuth PSK，使用 IKEv1 主模式，组名留空。仅支持激进模式的客户端无法连接。

<a name="manage"></a>

## 5. 日常管理与维护

### 5.1 在线设备与证书管理

在「在线设备」查看会话。设备丢失时，在「IKEv2 管理」吊销对应证书。设备到期前可续签，随后需重新导入配置。

### 5.2 访问权限与高级设置

只访问家庭 NAS 时可仅允许家庭局域网访问。两项都关闭时只能建立隧道。例如，关闭局域网访问后，所有 VPN 用户都无法通过 VPN 访问家里的 NAS。以后可能支持按账号单独设置。

<a name="restore"></a>

### 5.3 加密备份、恢复与迁移

在初始化向导选择「全量加密备份」，把 `ipsec-manager.enc` 和恢复密钥分开离线保管。**密钥遗失无法找回。** 外部防火墙规则和代理订阅需另行备份。

迁移前停止在旧路由器签发证书。新设备准备同名接口，在空实例选择「从备份恢复」，上传最新备份并输入密钥。预览并核对 CA 指纹、设备及吊销记录后再确认。

### 5.4 常见问题与故障排查

<details>
<summary>安装后找不到 VPN 菜单？</summary>

重新登录 HTTPS LuCI 并强制刷新。执行 `ubus list | grep '^ike[.]'`，应能看到 ike.setup、ike.manager 和 ike.compat。

</details>

<details>
<summary>在外网无法连接？</summary>

检查 DDNS 解析、公网 IPv4、上级 UDP 500/4500 转发、设备时间和证书有效期。参阅[分步排查指南](docs/v4-x86-install.md)。

</details>

<details>
<summary>已连接却打不开家庭 NAS？</summary>

检查家庭局域网权限、出口接口和网段冲突。先用 NAS 的内网 IP 测试，若正常，再检查域名解析。

</details>

### 5.5 升级与卸载

升级前先备份，按[发布说明](docs/release.md)核对升级路径。本版安装器支持从 4.0.0-r1、r2 原地升级。

<details>
<summary>卸载插件并保留配置</summary>

先备份。以下命令重新下载并校验安装脚本，再清理受管规则。敏感数据保留在 `/etc/ike-manager`，重装时会复用。

```sh
(set -e; f=$(mktemp /tmp/ike.XXXXXX); trap 'rm -f "$f"' EXIT; wget -T 15 -O "$f" https://gitlab.com/lisiimage/ikevpn/-/raw/main/install.sh && echo "33732bbd489a466c2765fe54a3698cf9b68548383283a6b8b918d2b63a561c0b  $f" | sha256sum -c - && sh "$f" remove)
```

</details>

---

[版本记录](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases) · [源码构建](docs/v4-packaging.md) · [反馈问题](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/issues) · [MIT License](LICENSE)

基于 strongSwan、xl2tpd 和 pppd，灵感来自 [setup-ipsec-vpn](https://github.com/hwdsl2/setup-ipsec-vpn)。
