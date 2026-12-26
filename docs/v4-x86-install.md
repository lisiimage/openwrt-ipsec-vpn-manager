# 从零安装 IPsec VPN 管理 4.0.0-r1

适用于已经装好 OpenWrt 25.12.7 或 ImmortalWrt 25.12.2 的全新路由器，支持范围见下表。安装时需要联网获取依赖。不要覆盖旧版。

## 1. 先确认设备和网络

1. 电脑接路由器的 LAN 口。用浏览器登录路由器，管理地址以电脑的默认网关为准。下文用 `192.168.1.1` 举例，地址不同请全部替换。
2. 在 **系统 → 管理权** 设置 root 密码。在 **状态 → 概览** 核对固件、架构和时间。确认 WAN 能上网、能解析域名、时间正确。先在 **系统 → 备份与升级** 下载配置备份。
3. 确认 HTTPS 管理页面可访问，例如 `https://192.168.1.1/`。遇到证书警告先核对地址和设备证书。仅支持 HTTP 时先按[项目 HTTPS 说明](../README.md#中文使用说明)启用 HTTPS。不要把管理端口暴露到公网。
4. Windows 打开 PowerShell，macOS 或 Linux 打开终端。输入以下命令，首次连接先核实路由器的 SSH 主机指纹。输入密码时没有回显，输入完按回车。

```sh
ssh root@192.168.1.1
```

看到路由器命令行后执行以下命令。

```sh
cat /etc/openwrt_release
uname -m
command -v apk
date
df -h / /tmp
```

检查发行版、版本、目标和软件包架构，须逐项匹配下表。

|固件 / Firmware|DISTRIB_TARGET|DISTRIB_ARCH|
|---|---|---|
|OpenWrt 25.12.7 / ImmortalWrt 25.12.2|x86/64|x86_64|
|OpenWrt 25.12.7 ARM64|armsr/armv8|aarch64_generic|
|OpenWrt 25.12.7 ARMv7|armsr/armv7|arm_cortex-a15_neon-vfpv4|
|OpenWrt 25.12.7 MIPSLE|malta/le|mipsel_24kc|

ARM 与 MIPSLE 仅验证表中 QEMU 平台。请核对 `DISTRIB_ARCH`，并确认有 apk 路径。若只有 opkg、固件版本不同或系统已运行其他 IPsec 服务，请停在这里。此指南不覆盖旧版迁移、定制固件和刷机。执行 `exit` 返回电脑终端。

## 2. 选择安装方式

路由器可访问 GitHub 时，按 [README 第 2 步](../README.md#中文使用说明)执行一键安装，看到 `Installed 4.0.0-r1` 后跳到第 6 步。以下第 3～5 步用于电脑代下载。

## 3. 在电脑下载并核验

打开 [4.0.0-r1 下载页](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v4.0.0-r1)，在 Assets 下载对应文件。全平台脚本为 install-multi.sh，校验清单为 SHA256SUMS-multi。旧 install.sh 仅适用于 x86_64。不要选 Source code。

|固件|文件|SHA-256|
|---|---|---|
|OpenWrt 25.12.7|`openwrt-25.12.7-x86_64-4.0.0-r1.tar.gz`|`6a24859fab1d5b260489b6087d37dbb8150ff2621a32a65690057dabd64c6d81`|
|ImmortalWrt 25.12.2|`immortalwrt-25.12.2-x86_64-4.0.0-r1.tar.gz`|`b4c65097d26724f1f0840114a84cf95bca0513b8ebf71fe07cdeb4444754158a`|
|OpenWrt 25.12.7 armsr/armv8|`openwrt-25.12.7-aarch64_generic-4.0.0-r1.tar.gz`|`3ea8a0526aa76f54873eda78b038ed50f1519a4fb032c64708142652884fba1d`|
|OpenWrt 25.12.7 armsr/armv7|`openwrt-25.12.7-arm_cortex-a15_neon-vfpv4-4.0.0-r1.tar.gz`|`01682ffb5181bd4cb21ef413c22c135625b17655fe1027ed379ad5c7551608ea`|
|OpenWrt 25.12.7 malta/le|`openwrt-25.12.7-mipsel_24kc-4.0.0-r1.tar.gz`|`23d4be90581cef40ccf9259d5c26102b43aec7228d77ac7cb3841acd6d2a6c3e`|

在下载目录打开终端。以下用 OpenWrt x86_64 举例。其他平台请把校验和上传命令中的文件名都换成上表对应项。Windows 用 `Get-FileHash 文件名`，macOS 用 `shasum -a 256 文件名`，Linux 用 `sha256sum 文件名`。核对完整摘要，相同才继续。

## 4. 上传至路由器

```sh
scp -O openwrt-25.12.7-x86_64-4.0.0-r1.tar.gz root@192.168.1.1:/tmp/ike4.tar.gz
ssh root@192.168.1.1
```

## 5. 在路由器解压并安装

下面命令从随包清单读取两个包的摘要。任一步失败请停止，先看第 7 节。APK 没有发行版签名，请只用核验过的项目发布包。

```sh
mkdir -m 700 /tmp/ike4 && cd /tmp/ike4 &&
tar -xzf /tmp/ike4.tar.gz &&
sha256sum -c SHA256SUMS &&
sh install-v4.sh "$(awk '/  ikev2-manager-core-/ {print $1}' SHA256SUMS)" "$(awk '/  luci-app-ikev2-manager-/ {print $1}' SHA256SUMS)"
```

看到 `Installed 4.0.0-r1` 后运行 `ubus list | grep '^ike[.]'`，检查 ike.setup、ike.manager 和 ike.compat。安装会刷新 rpcd，原网页可能需要重新登录。

## 6. 让第一台设备连上

1. 用 HTTPS 重新登录，打开 **VPN → IPsec VPN 管理 → 初始化向导**。菜单没有更新时强制刷新，或打开 `https://192.168.1.1/cgi-bin/luci/admin/vpn/ipsec`。
2. 第一次建议先只选 **IKEv2**。动态公网 IPv4 先配置 DDNS，填写自己的域名，不加协议和端口。固定公网 IPv4 可以直接选固定地址。不要填示例域名或路由器的 LAN 地址。
3. 主路由通常以 WAN 为监听与互联网出口，以 LAN 为家庭接口。PPPoE 常见设备名为 `pppoe-wan`。按用途选择家庭局域网和互联网权限，只开需要的权限。选择客户端能访问的 DNS，地址池不与家里、外出端和其他 VPN 网段重叠。首装可暂不启用代理。
4. 点 **核对配置 → 确认应用**。已有备份需要恢复时，在空实例选 **从备份恢复**，不要另建 CA。
5. 在 **IKEv2 管理 → 新增设备** 输入独立名称，如 `Phone-01`，选择对应格式，点 **签发并生成配置**。下载加密配置，另存只显示一次的密码。不要给多台设备共用证书。
6. 在客户端导入并信任自己的测试 CA，按所选客户端配置 VPN。P12 是证书容器，Windows 还需要另建 IKEv2 连接并配置认证参数。各客户端验证范围见[报告](v4-release-test-results.md)。
7. 从外部网络连接，查看管理页在线设备和收发字节，再尝试访问授权的内网设备。上游有 NAT 时，需将 UDP 500、4500 转发至 VPN 路由器；使用原生 ESP 时还需允许 IP 协议 50。不要开放公网 UDP 1701、SSH 或 LuCI。运营商共享地址可能无法入站，DDNS 本身不能解决该问题。
8. 点 **加密备份**，下载全部协议的备份，将恢复密钥分开保管。固件系统备份也可能包含私钥，不要公开上传。

## 7. 遇到问题

若 apk 提示重启会丢失本地软件包，请先确认系统已从持久化磁盘启动。不要在临时 initramfs 中强制安装。

|现象|处理|
|---|---|
|找不到 ssh 或 scp|Windows 在可选功能安装 OpenSSH 客户端。找不到本地文件时确认终端所在目录和文件名。|
|校验失败或架构不匹配|重新确认固件及对应压缩包，不要修改校验值、改后缀或强装。|
|apk 下载失败、内核依赖不匹配|检查时间、DNS、空间和本机发行版的软件源。不要把另一发行版的仓库混进来。|
|rpcd not ready|稍后重新查看三个对象，运行 `logread | grep -E 'rpcd|ucode|ike-'`。对外求助前遮盖地址和敏感信息。|
|Missing state.json 或 compat.json|停止初始化，保留现有配置并从完整备份恢复。|
|需要卸载|先备份，在原解压目录执行 `sh install-v4.sh remove`。临时目录重启会消失，可重新上传并校验解压。卸载保留管理状态。|
