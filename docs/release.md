# IPsec VPN Manager 4.0.0-r2

修复了更换 CA 后 strongSwan 仍可能信任旧证书的问题。移除受管 CA、检测到同名旧 CA 后重新初始化，以及更换 CA 失败回滚时，程序会按需清空并从磁盘重载凭据。日常吊销列表刷新仍为增量加载。

**升级前请备份。** 如果其他程序通过 VICI 动态注入凭据且没有写入磁盘，清空重载可能导致这些凭据丢失。共用 strongSwan 的用户请先确认能恢复这些凭据。升级本身不会轮换 CA。

OpenWrt 25.12.7 和 ImmortalWrt 25.12.2 共用四个架构包。两个系统均已在下表所列 QEMU 目标上完成从 4.0.0-r1 升级、卸载及重装验证。仅适用于 apk 系统，不覆盖其他硬件目标、opkg 和 iStoreOS。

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

先备份系统。下载 install.sh 或 `ikev2-manager-4.0.0-r2-<DISTRIB_ARCH>.tar.gz`，按 SHA256SUMS 核验。APK 未由发行版官方签名。GitHub 自动生成的源码压缩包仅供开发。

本次补充验证仅覆盖包生命周期。未完整验证移动设备和 macOS 真机、改域后 P12 重导入、跨架构恢复后的吊销拒绝、实际代理分流及长稳运行。商店收录另行进行。

## English

This update fixes stale CA trust in strongSwan after CA replacement and reloads the previous credentials on rollback. Regular CRL updates remain incremental. Back up before upgrading from 4.0.0-r1. Removing or replacing the managed CA can clear credentials that other services supplied only through VICI. Make sure you can restore them. Upgrading alone does not rotate the CA.

OpenWrt 25.12.7 and ImmortalWrt 25.12.2 share the same four archives, one per ABI. Use install.sh or the matching ikev2-manager archive and verify SHA256SUMS. The same APK pair passed upgrades from 4.0.0-r1, removal and reinstallation on each matching QEMU target. Use the firmware’s own feeds. Testing was limited to virtual machines. These packages are not distribution-signed. Removal retains sensitive state under /etc/ike-manager.
