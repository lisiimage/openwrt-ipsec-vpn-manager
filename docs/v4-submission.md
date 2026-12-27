# 4.0.0-r2 上架材料

[项目](https://github.com/lisiimage/openwrt-ipsec-vpn-manager) · [问题反馈](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/issues) · [固定版本](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v4.0.0-r2) · [MIT](../LICENSE) · [安装教程](v4-x86-install.md) · [包测试](v4-packaging.md)

## iStore

维护者为 Lisiimage <lisiimage@gmail.com>，GitHub 为 lisiimage，负责应用及软件包的后续维护。首轮目标为 iStoreOS 25.12 x86_64 APK，商店使用随元包分发的图标，LinkEaseFull 桌面使用通用图标。当前验收和投稿状态见 [iStoreOS 投稿进度](istore-submission-progress.md)。

标题为「IPsec VPN 管理 / IPsec VPN Manager」。简介和依赖见[元数据](../openwrt/istore.mk)。投稿附[iStore 已安装卡片](images/istore/store-installed.png)、[桌面启动](images/istore/desktop-entry.png)、[IKEv2 在线会话](images/istore/ikev2-online.png)及[商店安装教程](istore-install.md)。截图来自仅含测试身份和实验网段的 iStoreOS 来宾。发布教程文件后核对元数据中的公开 URL。

建议 PR 标题为 `ikev2-manager: add IPsec VPN Manager for LuCI`。

> 新增 ikev2-manager-core、luci-app-ikev2-manager 和 app-meta-ikev2-manager，提供设备证书、吊销、账号及加密备份管理。原生助手按需运行。入口为 VPN → IPsec VPN 管理。首轮申请 iStoreOS 25.12 x86_64 APK，由 Lisiimage（lisiimage@gmail.com）维护。
>
> 在 iStoreOS 25.12.5-2026092410 x86_64 上，通过隔离签名测试源验证 iStore 安装、打开、升级、卸载和重装。实际双击 LinkEaseFull 桌面图标打开内嵌 LuCI。独立 Debian strongSwan 客户端使用签发的设备证书完成 IKEv2 握手，通过 ESP AES-GCM-256 隧道访问实验 LAN。卸载移除受管配置和入口，保留本机证书与配置状态。公共目录搜索待发布后验证。
>
> App Hub 推送预演仅涉及本应用的核心、LuCI 和元包三个映射，未启用删除。投稿附商店教程和测试截图。

### 桌面入口

依据 [LinkEase 注册规范](https://github.com/istoreos/istoreos-app-hub/blob/main/docs/architecture/linkease-app-registration.md)，仅 iStore 导出的 LuCI 包持有[清单](../openwrt/ikev2-manager-plugin.json)。标准入口指向 /usr/share/ikev2-manager/ikev2-manager-plugin.json。兼容入口只在空位创建，卸载只移除仍指向本应用的链接。桌面使用通用图标。商店的 logo.png 按[元数据说明](https://github.com/istoreos/openwrt-app-meta/blob/main/README.md)放入元包，限制为 256×256 和 50 KB 以内。

### 同步预演

在本仓库执行以下命令。HUB 指向已检出的 istoreos-app-hub。配置仅含本应用，不可替换上游全局 syncapps.yaml。新建的临时目录供检查，避免同步到实际仓库。

```sh
work=$(mktemp -d)
sh tools/export-feed.sh "$work/stage" istore
cp openwrt/syncapps.yaml "$work/stage/"
mkdir -p "$work/legacy/openwrt-app-actions/applications" "$work/legacy/openwrt-app-meta/applications"
go -C "$HUB/tools" build -o "$work/syncapps" ./cmd/syncapps
(cd "$work/stage" && LEGACY_ROOT="$work/legacy" "$work/syncapps" --config syncapps.yaml --app ikev2-manager --direction push --dry-run)
```

使用 App Hub 的 syncapps，对独立检出的两个目标仓库完成推送预演，3 组映射，3 次 rsync，0 警告。核对[投稿进度记录](istore-submission-progress.md)中的基线、验收范围和发布条件。

## ImmortalWrt

[packages #2039](https://github.com/immortalwrt/packages/pull/2039) 已提交，[LuCI #757](https://github.com/immortalwrt/luci/pull/757) 保持 Draft，待核心可用后转正式评审。两份 PR 均已披露「100% by GPT 6.3 Astra」。上游 LuCI 的翻译和打包配方独立维护。下文保留早期投稿草稿，以实际 PR 为准。

按 [packages AI 说明](https://github.com/immortalwrt/packages/blob/master/AI_POLICY.md)及 [LuCI AI 说明](https://github.com/immortalwrt/luci/blob/master/AI_POLICY.md)，由贡献者本人审阅、验证并签署，按 PR 模板勾选并披露实际 AI 辅助范围，不给工具添加作者身份。可据实补充以下草稿，不要声称未做的人工测试。

> AI assistance was used for packaging code, installation and removal hooks, documentation, test automation and drafting the submission. The release checks and their limits are documented in the project.

先建 dist 目录，用 `sh tools/export-feed.sh dist/immortal-feed` 导出两份独立源码目录，按[提交清单](v4-distribution.md)先投核心再投页面。两份草稿如下。提交时附上真实分支、SDK、架构、构建和安装日志，并关联两个 PR。

### packages

`ikev2-manager-core: add native helpers for IPsec VPN Manager`

> Add MIT-licensed on-demand helpers for certificate operations, encrypted backup archives and managed PPP disconnection. The package links against libopenssl and installs no standalone daemon. Source is included under src. The LuCI package requires the matching core release.

### luci

`luci-app-ikev2-manager: add IPsec VPN management`

> Manage IKEv2 device certificates, revocation, L2TP/IPsec and Cisco XAuth through LuCI. The UI requires ikev2-manager-core at the same version and uses rpcd for privileged operations. Package hooks handle activation and retirement. Back up before removing. Sensitive state is retained for reinstallation.

## 权限、隐私与卸载

- 仅向可信管理员开放 HTTPS LuCI。按 [RPC ACL](../root/usr/share/rpcd/acl.d/ike-manager.json) 分配权限。读取可见设备与状态，写入可签发、导出、吊销凭据、断开会话及改变网络配置。不要把管理口暴露到公网。
- 核心在路由器本地处理密钥。安装脚本向 GitHub 请求项目包，apk 访问固件软件源。配置操作会调整受管防火墙规则、加载 strongSwan 配置并可能中断会话。安装刷新 rpcd。已有独立 VPN 服务时先检查冲突。
- 卸载清理托管运行资源，保留 /etc/ike-manager/state.json 和 compat.json。系统备份和导出文件须按敏感资料保护，恢复密钥单独保管。出售或移交设备前安全清除数据。问题反馈只提供脱敏日志。
