# 从零安装 IPsec VPN 管理 4.0 预览版

> 下列校验值仅适用于 r4。拿到 r5 或商店版请先看[标准包安装与维护](v4-packaging.md)，不要套用 r4 命令。

适用于**已经装好固件、能打开管理页面、尚未配置 VPN** 的 x86_64 软路由。以下使用 `4.0.0_pre4-r4`。正式版发布后请使用对应版本的包和校验值。当前仅建议在可恢复的测试设备上安装。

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

检查发行版、版本、目标 `x86/64`、处理器 `x86_64`，并确认有 apk 路径。若只有 opkg、固件版本不同或系统已运行其他 IPsec 服务，请停在这里。此指南不覆盖旧版迁移、定制固件和刷机。执行 `exit` 返回电脑终端。

## 2. 只选与固件完全对应的压缩包

|固件|文件名|
|---|---|
|OpenWrt 25.12.7 x86_64|openwrt-x86_64-4.0.0_pre4-r4.tar.gz|
|ImmortalWrt 25.12.2 x86_64|immortalwrt-x86_64-4.0.0_pre4-r4.tar.gz|

本次本地构建在项目的 `dist/r4/`，没有随源码提交。只拿到 GitHub 源码时，请向构建者索取对应压缩包，或查看[发布页](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases)是否已有对应版本。不要用 GitHub 的 Source code 压缩包代替。拿不到匹配包就不要继续。不要运行旧版 `install.sh`。

## 3. 从电脑上传

将选好的压缩包放到电脑的下载目录，在该目录打开终端。**下面两条命令只执行一条。** 保留大写字母 O，兼容没有 SFTP 服务的 OpenWrt。

**OpenWrt**

```sh
scp -O openwrt-x86_64-4.0.0_pre4-r4.tar.gz root@192.168.1.1:/tmp/ipsec-r4.tar.gz
```

**ImmortalWrt**

```sh
scp -O immortalwrt-x86_64-4.0.0_pre4-r4.tar.gz root@192.168.1.1:/tmp/ipsec-r4.tar.gz
```

上传完成后，再从电脑执行 `ssh root@192.168.1.1`。后面的命令都在路由器上执行。

## 4. 核对文件

```sh
sha256sum /tmp/ipsec-r4.tar.gz
```

与下表对应行逐字核对。**不一致就停止，不要解压或运行脚本。** 这些值只对应本次提供的压缩包，重新打包可能改变摘要。

|固件|本次压缩包 SHA-256|
|---|---|
|OpenWrt|`d0f01f6f44ac828bfb5ae56cdc36e4e6f492444d35b50b51b2bc8f2884da26ae`|
|ImmortalWrt|`c2a0ccee0e54fc58378178b4b5776d1a8f4b376c6b8e1832338d776d8c9f3ba6`|

确认一致后解压到独立临时目录。

```sh
work=$(mktemp -d) && cd "$work" && tar -xzf /tmp/ipsec-r4.tar.gz && sha256sum -c SHA256SUMS
```

两份 APK 和 `install-v4.sh` 均应显示 OK。不要中途退出 SSH 或重启。安装器会联网下载对应固件的依赖，不能仅上传 LuCI 包。

## 5. 选择对应的安装命令

**OpenWrt 25.12.7 x86_64 专用**

```sh
sh install-v4.sh b1ea320cbabc4d10c151bf160b277974aeb6e3e2c06fed71e39f3afe19fa70fa bef1f522740d9a5d3da1672bf66efb802be7bd94c2982b8e15bfd849ee479ee7
```

**ImmortalWrt 25.12.2 x86_64 专用**

```sh
sh install-v4.sh b2111a14ba8c78fc5ed70d99d7ed132cb0a3239763b22c049bc3acad80c3fc4b bef1f522740d9a5d3da1672bf66efb802be7bd94c2982b8e15bfd849ee479ee7
```

等待出现 `Installed 4.0.0_pre4-r4`，再执行以下命令。

```sh
ubus list | grep '^ike[.]'
```

应同时看到 `ike.compat`、`ike.manager`、`ike.setup`。安装器会重启 rpcd，浏览器可能需要重新登录。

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

|现象|处理|
|---|---|
|找不到 ssh 或 scp|Windows 在可选功能安装 OpenSSH 客户端。找不到本地文件时确认终端所在目录和文件名。|
|校验失败或架构不匹配|重新确认固件及对应压缩包，不要修改校验值、改后缀或强装。|
|apk 下载失败、内核依赖不匹配|检查时间、DNS、空间和本机发行版的软件源。不要把另一发行版的仓库混进来。|
|rpcd not ready|稍后重新查看三个对象，运行 `logread | grep -E 'rpcd|ucode|ike-'`。对外求助前遮盖地址和敏感信息。|
|Missing state.json 或 compat.json|停止初始化，保留现有配置并从完整备份恢复。|
|需要卸载|先备份，在原解压目录执行 `sh install-v4.sh remove`。临时目录重启会消失，可重新上传并校验解压。卸载保留管理状态。|
