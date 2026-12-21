# OpenWrt IPsec VPN Manager · v3.3.0-r3

## 中文

- **VPN → IPsec VPN 管理** 统一入口。初始化向导、IKEv2 管理、L2TP/Cisco IPsec管理可在同一页切换，保留未提交的输入。旧书签仍可用。
- 三种协议均显示在线用户、连接及隧道地址、时长和双向流量。支持按会话断开。每 5 秒刷新，待确认的 IKEv2 会话不计入在线，L2TP 按已登录 PPP 会话统计。
- 新增[中文入门指南](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.3.0-r3/README.md#中文使用说明)，覆盖 LuCI HTTPS、向导和客户端安装。

先备份。升级会重启 rpcd，L2TP 用户可能需要重连。HTTP 仅可查看。已在 OpenWrt 25.12.7 x86_64 测试。APK 未签名，脚本内置 SHA-256。请在路由器终端运行下方命令。

## English

- **VPN → IPsec VPN 管理** combines Setup, IKEv2 and L2TP/Cisco IPsec in one tabbed page. Switching preserves drafts. Old bookmarks still work.
- All three protocols display identities, peer and tunnel addresses, duration and traffic in both directions. Disconnect individual sessions. The page refreshes every five seconds, excludes pending IKEv2 sessions and counts authenticated PPP calls for L2TP.
- The [English guide](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.3.0-r3/README.md#english-guide) covers HTTPS, setup and client installation.

Back up first. Upgrading restarts rpcd and may disconnect L2TP clients. HTTP is view-only. Tested on OpenWrt 25.12.7 x86_64. The APK is unsigned. The installer pins its SHA-256. Run this command on the router.

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.3.0-r3/install.sh && sh /tmp/ipsec-install.sh
```
