# IPsec VPN Manager 4.0.0-r1

仅供全新安装，要求 apk 及匹配的内核与软件源。ARM 和 MIPSLE 完成 QEMU 安装、卸载和重装验证。未覆盖其他硬件目标、opkg 或 iStoreOS。

|固件 / Firmware|DISTRIB_TARGET|DISTRIB_ARCH|
|---|---|---|
|OpenWrt 25.12.7 / ImmortalWrt 25.12.2|x86/64|x86_64|
|OpenWrt 25.12.7 ARM64|armsr/armv8|aarch64_generic|
|OpenWrt 25.12.7 ARMv7|armsr/armv7|arm_cortex-a15_neon-vfpv4|
|OpenWrt 25.12.7 MIPSLE|malta/le|mipsel_24kc|

- 原生核心与 LuCI 分包，路由器不再需要 Python。页面严格依赖同版本核心。
- 支持 IKEv2 证书签发与吊销、加密备份、L2TP/IPsec 和 Cisco XAuth。建议优先使用 IKEv2。
- 包管理器钩子负责激活、刷新和卸载清理。卸载后保留含敏感信息的 `/etc/ike-manager`。

[安装指南](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/main/docs/v4-x86-install.md) · [测试记录](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/main/docs/v4-release-test-results.md)

先备份系统。下载 install-multi.sh 或对应固件的 tar.gz，按 SHA256SUMS-multi 核验。原 install.sh 和 SHA256SUMS 保留供 x86_64 使用。APK 未由发行版官方签名。GitHub 自动生成的源码压缩包仅供开发。不要直接覆盖 v3 或预览版。回退应恢复之前的固件及配套备份，勿让旧程序直接读取新版状态。

r5 已验证两种固件的虚拟机安装、卸载及重装。正式包重新构建，未重复整套来宾测试。未完整验证移动设备和 macOS 真机、改域后 P12 重导入、跨架构恢复后的吊销拒绝、实际代理分流及长稳运行。商店收录另行进行。

## English

Fresh apk installs only on the targets above. Use the matching archive or install-multi.sh and verify SHA256SUMS-multi. ARM and MIPSLE lifecycle checks used QEMU. These are project builds without distribution signing. Do not install over v3 or preview builds. Keep a full system backup for rollback.

The native core replaces the Python runtime. LuCI requires the exact core version. Package hooks activate services and clean up managed resources on removal, retaining sensitive state in /etc/ike-manager. x86_64 lifecycle tests covered r5. The three additional OpenWrt targets passed install, removal and reinstall checks on 4.0.0-r1 in QEMU. Physical client coverage, migration and store integration remain incomplete.
