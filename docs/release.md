# IPsec VPN Manager 4.0.0-r3

勾选 L2TP/IPsec 后，若系统默认 xl2tpd 占用 UDP 1701 或已开启自启，向导会检查是否可接管。确认没有其他 L2TP 业务后，点 **释放端口并继续初始化**。取消会保留表单。应用失败时程序尝试恢复原服务和自启状态，请留意回滚提示。也可在 **L2TP/Cisco IPsec管理 → 释放系统 L2TP 端口** 手动处理。看到 **初始化成功** 后点 **完成**。

**升级前请备份。** 如果其他程序通过 VICI 动态注入凭据且没有写入磁盘，清空重载可能导致这些凭据丢失。共用 strongSwan 的用户请先确认能恢复这些凭据。升级本身不会轮换 CA。

树莓派 4B 已在 OpenWrt 25.12.7 上手动验证初始化。NanoPi 三款只做了选包和依赖模拟。

|平台 / Platform|DISTRIB_TARGET|DISTRIB_ARCH|
|---|---|---|
|x86_64|x86/64|x86_64|
|ARM64|armsr/armv8|aarch64_generic|
|树莓派 4B / Pi 4B (OpenWrt 25.12.7)|bcm27xx/bcm2711|aarch64_cortex-a72|
|NanoPi R2S / R4S / R5S|rockchip/armv8|aarch64_generic|
|ARMv7|armsr/armv7|arm_cortex-a15_neon-vfpv4|
|MIPSLE|malta/le|mipsel_24kc|

- 原生核心与 LuCI 分包，路由器不再需要 Python。页面严格依赖同版本核心。
- 支持 IKEv2 证书签发与吊销、加密备份、L2TP/IPsec 和 Cisco XAuth。建议优先使用 IKEv2。
- 包管理器钩子负责激活、刷新和卸载清理。卸载后保留含敏感信息的 `/etc/ike-manager`。

[一键安装](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v4.0.0-r3/README.md#中文使用说明) · [测试记录](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/main/docs/v4-release-test-results.md)

先备份系统。下载 install.sh 或 `ikev2-manager-4.0.0-r3-<DISTRIB_ARCH>.tar.gz`，按 SHA256SUMS 核验。APK 未由发行版官方签名。GitHub 自动生成的源码压缩包仅供开发。

未完整验证移动设备和 macOS 真机、改域后 P12 重导入、跨架构恢复后的吊销拒绝、实际代理分流及长稳运行。商店收录另行进行。

## English

When L2TP/IPsec is selected, review any prompt to take over the idle system xl2tpd service. Confirm only if no other L2TP service needs it. Cancel keeps your input. On failure the wizard attempts to restore the previous service and startup state. Check the rollback message. Manual release remains on the L2TP/Cisco tab. After **初始化成功** (setup complete), click **完成** (Done). Back up before upgrading. Verify SHA256SUMS. Packages are not distribution-signed.
