# IPsec VPN Manager 4.0.0-r1

适用于全新安装的 **OpenWrt 25.12.7** 和 **ImmortalWrt 25.12.2**，仅限 x86_64、apk、匹配的内核与软件源。两个压缩包不能混用。未发布 opkg、ARM、MIPS 或 iStoreOS 安装包。

- 原生核心与 LuCI 分包，路由器不再需要 Python。页面严格依赖同版本核心。
- 支持 IKEv2 证书签发与吊销、加密备份、L2TP/IPsec 和 Cisco XAuth。建议优先使用 IKEv2。
- 包管理器钩子负责激活、刷新和卸载清理。卸载后保留含敏感信息的 `/etc/ike-manager`。

[安装指南](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v4.0.0-r1/docs/v4-x86-install.md) · [测试记录](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v4.0.0-r1/docs/v4-release-test-results.md)

先备份系统。下载 install.sh 或对应固件的 tar.gz，按 SHA256SUMS 核验。APK 未由发行版官方签名。GitHub 自动生成的源码压缩包仅供开发。不要直接覆盖 v3 或预览版。回退应恢复之前的固件及配套备份，勿让旧程序直接读取新版状态。

r5 已验证两种固件的虚拟机安装、卸载及重装。正式包重新构建，未重复整套来宾测试。未完整验证移动设备和 macOS 真机、改域后 P12 重导入、跨架构恢复后的吊销拒绝、实际代理分流及长稳运行。商店收录另行进行。

## English

Fresh installs only on x86_64 OpenWrt 25.12.7 and ImmortalWrt 25.12.2 with apk. Use the matching archive or install.sh and verify SHA256SUMS. These are project builds without distribution signing. Do not install over v3 or preview builds. Keep a full system backup for rollback.

The native core replaces the Python runtime. LuCI requires the exact core version. Package hooks activate services and clean up managed resources on removal, retaining sensitive state in /etc/ike-manager. VM lifecycle tests covered r5. The final rebuild has limited verification. Physical client coverage, migration and store integration remain incomplete.
