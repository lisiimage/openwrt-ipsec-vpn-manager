# 4.0.2-r7 试构建记录

2026-12-30。此编号仅用于试构建。应用源码见 [753322f](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/commit/753322f)。后续测试工作流修订没有更改安装内容。

## 代码与打包

- [五架构试构建](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/runs/52678348544) 全部通过，含 x86_64 商店页面包复编译、语言文件和桌面入口检查。模拟安装通过，回下载的五个压缩包和 install.sh 均通过 SHA-256 校验。发布和对外投稿任务均跳过。

- [共用源码检查](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/runs/52678344231) 通过。覆盖版本、安装钩子、文件一致性、翻译目录以及中英文离线管理页与向导。
- [Linux 后端回归](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/runs/52678956872) 通过。87 项 Python 测试，另有 L2TP 端口接管测试。测试使用临时目录和模拟服务。向导传输测试使用隔离运行器的 root 身份，以验证实际所有权要求。
- [ImmortalWrt 只读准备](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/runs/52678344027) 通过。25.12.2 x86_64 SDK 编译两个 APK。两份补丁分别对 packages c23d919 和 luci 541e038 通过 git apply --check，未更改上游 PO。产物使用提交归档，仅作预演。

## 隔离升级

两台测试机均使用独立写入层和受限的用户态网络。通过本地 APK 离线升级，未调用公共商店发布接口。升级后及重启后分别核对 state.json 与 compat.json 的 SHA-256，均与升级前一致。ike.setup、ike.manager、ike.compat 的 status 调用均成功。

| 测试系统 | 升级前 | 验证结果 |
|---|---|---|
| iStoreOS 25.12.5 x86_64 | 核心 r1、LuCI r1、元包 r2 | 三包均为 4.0.2-r7。桌面注册链接存在，错误模块 HTTP 200。LuCI 运行时加载 zh-cn 后逐条核对 452 条翻译，无差异。 |
| ImmortalWrt SNAPSHOT r43295-2fe3065ade x86_64 | 核心 r2、LuCI r4 | 使用对应开发版 SDK 另行编译，两包均为 4.0.2-r7。错误模块存在，重启后 strongSwan 列出 IKEv2 连接配置。 |

本次未验证公共商店索引更新、Weblate 发布后的中文语言包、实体路由器或远程 VPN 客户端实际通信。历史版本的设备测试不能代替候选包的通信测试。正式发布会重新构建，需按最终附件复核摘要。

## 隔离测试包摘要

下列是测试机安装的本地构建，不是正式下载文件。

```text
a10d5427fa25316150ca18a47f54a1c1bea17e35f9b0b7193a894c124bfcbab5  immortal-snapshot/ikev2-manager-core-4.0.2-r7.apk
1c18bfd29b45446eafc4a482e079990b6862da3cfdc56875d9a518e134f484ea  immortal-snapshot/luci-app-ikev2-manager-4.0.2-r7.apk
810f2733a3c604a36030f10457dfe9100c88f2e514cb0b9642ea64b69864dbf3  istore/app-meta-ikev2-manager-4.0.2-r7.apk
75f0dde621ab948eb5290a2a48ffb4eacd565d67958a4d2553b72459db6505dc  istore/ikev2-manager-core-4.0.2-r7.apk
b0c1f8db9a9174d0181b90d9e32fcead30841d0e89b4bfc07a2b8c799322e1d6  istore/luci-app-ikev2-manager-4.0.2-r7.apk
```
