# OpenWrt IPsec VPN Manager · v3.2.1-r1

## 中文

修复兼容接入页日志误显示为空的问题。新增初始化向导记录、展开后自动刷新和读取错误提示。修复部分 macOS 客户端因未收到服务器证书而立即断开的问题。升级后使用原配置重新连接即可。

在路由器上执行下方安装命令，再从 HTTPS LuCI 进入 **VPN → IPsec Setup / 初始化向导**。如需迁移，先恢复再初始化。请保存下载的加密备份和单独的恢复密钥。升级前先备份。安装包未签名，脚本内置本版本 SHA-256。详情请看[中文说明](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.2.1-r1/README.md#中文使用说明)。

## English

Fixes empty compatibility logs, includes setup events, refreshes expanded logs and reports read failures separately. IKEv2 now sends the server certificate even when macOS omits CERTREQ. Retry your existing profile after upgrading.

Run the command below on your router. Open HTTPS LuCI → **VPN → IPsec Setup**. Restore existing backups before initialization. Save your archive and recovery key separately. Back up before upgrading. The APK is unsigned and the installer pins this release’s SHA-256. See the [English guide](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.2.1-r1/README.md#english-guide).

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.2.1-r1/install.sh && sh /tmp/ipsec-install.sh
```
