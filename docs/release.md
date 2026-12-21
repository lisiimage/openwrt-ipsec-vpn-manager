# OpenWrt IPsec VPN Manager · v3.2.0-r1

## 中文

VPN 客户端可独立选择互联网和家庭局域网访问权限，新安装默认全选。接口自动选择，可在高级设置中修改。升级和旧备份恢复保留原转发规则，核对权限并确认应用后切换。已在 OpenWrt 25.12.7 x86_64 隔离环境验证三种协议、两种网络部署和四种权限组合。未测试真实公网与手机。

在路由器上执行下方安装命令，再从 HTTPS LuCI 进入 **VPN → IPsec Setup / 初始化向导**。如需迁移，先恢复再初始化。请保存下载的加密备份和单独的恢复密钥。升级前先备份。安装包未签名，脚本内置本版本 SHA-256。详情请看[中文说明](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.2.0-r1/README.md#中文使用说明)。

## English

Internet and Home LAN permissions are independent and both are enabled on fresh setups. Override detected devices in Advanced. Upgrades and old backups retain legacy forwarding until you review and apply the new settings. Tested all four combinations with three protocols on isolated dual-interface and single-NIC networks on OpenWrt 25.12.7 x86_64. Public Internet and physical phones were not tested.

Run the command below on your router. Open HTTPS LuCI → **VPN → IPsec Setup**. Restore existing backups before initialization. Save your archive and recovery key separately. Back up before upgrading. The APK is unsigned and the installer pins this release’s SHA-256. See the [English guide](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v3.2.0-r1/README.md#english-guide).

```sh
wget -O /tmp/ipsec-install.sh https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/download/v3.2.0-r1/install.sh && sh /tmp/ipsec-install.sh
```
