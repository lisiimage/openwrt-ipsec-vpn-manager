# 4.0.0-r1 上架材料

[项目](https://github.com/lisiimage/openwrt-ipsec-vpn-manager) · [问题反馈](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/issues) · [固定版本](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/releases/tag/v4.0.0-r1) · [MIT](../LICENSE) · [安装教程](v4-x86-install.md) · [包测试](v4-packaging.md)

## iStore

标题为「IPsec VPN 管理 / IPsec VPN Manager」。简介和依赖见[元数据](../openwrt/istore.mk)。截图候选为[初始化](images/setup.jpg)、[证书管理](images/manager.jpg)和[兼容模式](images/compat.jpg)。提交前按商店实际版本核对截图，清除任何真实身份、域名、IP、二维码和密钥。

建议 PR 标题为 `ikev2-manager: add IPsec VPN Manager for LuCI`。

> 新增 ikev2-manager-core、luci-app-ikev2-manager 和 app-meta-ikev2-manager，提供设备证书、吊销、账号及加密备份管理。原生助手按需运行。入口为 VPN → IPsec VPN 管理。要求匹配版本的 strongSwan、PPP、fw4 和内核模块。本次 iStore 申请范围暂定 x86_64 apk。请确认目标 iStoreOS 分支及依赖可用性。

### 桌面入口

依据 [LinkEase 注册规范](https://github.com/istoreos/istoreos-app-hub/blob/main/docs/architecture/linkease-app-registration.md)，仅 iStore 导出的 LuCI 包持有[清单](../openwrt/ikev2-manager-plugin.json)。标准入口指向 /usr/share/ikev2-manager/ikev2-manager-plugin.json。兼容入口只在空位创建，卸载只移除仍指向本应用的链接。使用通用图标。若提供自定义 logo.png，按[元数据说明](https://github.com/istoreos/openwrt-app-meta/blob/main/README.md)放入元包，限制为 256×256 和 50 KB 以内。

### 同步预演

在本仓库执行以下命令。HUB 指向已检出的 istoreos-app-hub。配置仅含本应用，不可替换上游全局 syncapps.yaml。新建的临时目录供检查，避免同步到实际仓库。

```sh
work=$(mktemp -d)
sh tools/export-feed.sh "$work/stage" istore
cp openwrt/syncapps.yaml "$work/stage/"
mkdir -p "$work/legacy/openwrt-app-actions/applications" "$work/legacy/openwrt-app-meta/applications"
go -C "$HUB/tools" build -o "$work/syncapps" ./cmd/syncapps
(cd "$work/stage" && LEGACY_ROOT="$work/legacy" "$work/syncapps" --config syncapps.yaml --app ikev2-manager --dry-run)
```

使用 App Hub d09b610 的 syncapps 和本地空目标执行双向预演，3 组映射，6 次 rsync，0 警告。正式 PR 前仍须合并本应用映射并检查真实目标树的差异，在目标系统验证商店安装、升级、卸载及重装。

## ImmortalWrt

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
