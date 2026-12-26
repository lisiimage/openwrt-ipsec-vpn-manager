# IPsec VPN Manager 4.0.0-r1

OpenWrt 25.12.7 和 ImmortalWrt 25.12.2 共用四个架构包。两个系统均已在下表所列 QEMU 目标上完成安装、卸载及重装验证。仅供使用 apk 的系统全新安装，不覆盖其他硬件目标、opkg 和 iStoreOS。

|平台 / Platform|DISTRIB_TARGET|DISTRIB_ARCH|
|---|---|---|
|x86_64|x86/64|x86_64|
|ARM64|armsr/armv8|aarch64_generic|
|ARMv7|armsr/armv7|arm_cortex-a15_neon-vfpv4|
|MIPSLE|malta/le|mipsel_24kc|

- 原生核心与 LuCI 分包，路由器不再需要 Python。页面严格依赖同版本核心。
- 支持 IKEv2 证书签发与吊销、加密备份、L2TP/IPsec 和 Cisco XAuth。建议优先使用 IKEv2。
- 包管理器钩子负责激活、刷新和卸载清理。卸载后保留含敏感信息的 `/etc/ike-manager`。

[安装指南](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/main/docs/v4-x86-install.md) · [测试记录](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/main/docs/v4-release-test-results.md)

先备份系统。下载 install-unified.sh 或 `ikev2-manager-4.0.0-r1-<DISTRIB_ARCH>.tar.gz`，按 SHA256SUMS-unified 核验。保留历史链接，无需重复安装。APK 未由发行版官方签名。GitHub 自动生成的源码压缩包仅供开发。不要直接覆盖 v3 或预览版。回退应恢复之前的固件及配套备份，勿让旧程序直接读取新版状态。

本次补充验证仅覆盖包生命周期。未完整验证移动设备和 macOS 真机、改域后 P12 重导入、跨架构恢复后的吊销拒绝、实际代理分流及长稳运行。商店收录另行进行。

## English

OpenWrt 25.12.7 and ImmortalWrt 25.12.2 share the same four archives, one per ABI. Use install-unified.sh or the matching ikev2-manager archive and verify SHA256SUMS-unified. Earlier assets remain for compatibility. The same APK pair passed installation, removal and reinstallation on each matching QEMU target. Use the firmware’s own feeds. No physical router testing or in-place migration from older versions is implied. These packages are not distribution-signed. Removal retains sensitive state under /etc/ike-manager.
