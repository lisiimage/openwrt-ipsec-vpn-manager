# OpenWrt IPsec VPN Manager · v3.1.0-r1

## 中文

新版向导支持域名（DDNS）和固定公网 IPv4 两种证书身份。首次设置自动选择 WAN、预填 DNS，支持手动选择接口。地址池已移入高级设置。已有网络设置保持不变。支持 LuCI 初始化、IKEv2 本地证书和 CRL、可选 L2TP/IPsec 与 Cisco XAuth、账号权限、日志以及全量加密备份恢复。已在 OpenWrt 25.12.7 x86_64 隔离环境验证。其他平台和真实公网客户端尚需自行验证。

在路由器上执行下方安装命令，再从 HTTPS LuCI 进入 **VPN → IPsec Setup / 初始化向导**。如需迁移，先恢复再初始化。请保存下载的加密备份和单独的恢复密钥。升级前先备份。安装包未签名，脚本内置本版本 SHA-256。详情请看[中文说明](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.1.0-r1/README.md#中文使用说明)。

## English

Choose a domain (DDNS) or static public IPv4 for the server certificate. The new wizard selects WAN and prefills DNS on first setup, supports manual overrides and keeps pools under Advanced. Existing settings are preserved. Includes LuCI setup, local IKEv2 PKI and CRLs, optional L2TP/IPsec and Cisco XAuth, account permissions, logs and encrypted backups of all managed profiles. Tested on isolated OpenWrt 25.12.7 x86_64. Other targets and public Internet clients require separate validation.

Run the command below on your router. Open HTTPS LuCI → **VPN → IPsec Setup**. Restore existing backups before initialization. Save your archive and recovery key separately. Back up before upgrading. The APK is unsigned and the installer pins this release’s SHA-256. See the [English guide](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.1.0-r1/README.md#english-guide).

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.1.0-r1/install.sh && sh /tmp/ipsec-install.sh
```
