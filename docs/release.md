# OpenWrt IPsec VPN Manager v3.4.0-r1

## 中文

- 支持 PPPoE 换址、IKEv2 起止地址、额外监听地址、旧客户端兼容模式和 TCP MSS。
- 可选 HomeProxy 联动。读取本机端口与标记，保留代理分流配置。可单独限制 VPN 客户端访问路由器本机服务。
- 高级选项随加密备份恢复。安装器检测手工修改的连接配置生成器。修改过旧版的用户请先看[迁移说明](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.4.0-r1/docs/upgrade.md)。
- [中文图文指南](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.4.0-r1/README.md#中文使用说明)

升级前下载备份，单独保管恢复密钥。请在维护窗口操作。APK 未签名，安装脚本固定校验 SHA-256。

## English

- PPPoE rebinding, custom IKEv2 lease range, secondary listener, legacy clients and TCP MSS.
- Optional HomeProxy integration reads local ports and mark without modifying proxy policy. Router access can be restricted independently.
- Encrypted backups preserve the new options. Locally edited renderers trigger an installer check. Review the [migration guide](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.4.0-r1/docs/upgrade.md) before upgrading a patched router.
- [Illustrated guide](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.4.0-r1/README.md#english-guide)

Save a backup and its recovery key separately. Schedule downtime. The APK is unsigned and the installer checks its pinned SHA-256.

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.4.0-r1/install.sh && sh /tmp/ipsec-install.sh
```
