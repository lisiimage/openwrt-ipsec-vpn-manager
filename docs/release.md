# IPsec VPN Manager v4.0.2-r7

## IPsec VPN 管理

- 管理页面、初始化向导和错误提示跟随 LuCI 语言。GitHub 与 iStore 包内置 452 条简体中文翻译。
- 三个渠道共用前后端源码，保留 L2TP 端口接管确认和失败回滚，合入旧版 OpenSSL 和 Linux 系统调用兼容性修复。
- GitHub 提供五种 ABI 的安装包。请按[安装指南](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/blob/v4.0.2-r7/docs/v4-x86-install.md)选择匹配的固件、设备和架构，升级前导出加密备份。

## 架构及验证范围

| iStore 申请架构 | GitHub 安装包 ABI |
|---|---|
| x86_64 | x86_64 |
| aarch64 | aarch64_generic、aarch64_cortex-a72 |
| arm | arm_cortex-a15_neon-vfpv4 |
| mipsel | mipsel_24kc |

iStoreOS 25.12.5 与 ImmortalWrt SNAPSHOT 的 x86_64 隔离环境已通过升级和重启验证。维护者另行确认手动 VPN 连通性测试通过。其他 ABI 已通过 OpenWrt SDK 编译，尚未逐一通过 iStoreOS 设备验证。请 App Hub 维护者核对各目标依赖和可用软件源后启用。商店可用性以实际索引为准。

## English

LuCI now follows the system language and includes Simplified Chinese in the GitHub and iStore packages. This release shares application sources across distribution channels and incorporates older OpenSSL and Linux compatibility fixes. Five OpenWrt ABI builds are available. The iStore submission requests four architecture families. Only x86_64 has been tested for iStoreOS upgrades. Back up before upgrading and use the archive matching your device.
