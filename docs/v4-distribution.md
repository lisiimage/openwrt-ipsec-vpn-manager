# 4.0 正式发布与软件仓库提交清单

**结论**　GitHub Release 可以作为上游源码和下载入口。iStore 收录和 ImmortalWrt 合并是两条独立流程。现有 r4 的手动安装成功不能证明商店安装也能完成服务配置。本文只做准备说明，未向外部仓库提交申请。

## 一、先确定对外承诺

|对象|现有证据|建议表述|
|---|---|---|
|OpenWrt 25.12.7 x86_64、ImmortalWrt 25.12.2 x86_64|r4 各自 SDK 的独立核心包，虚拟机安装及冷启动通过|仅列对应固件版本，勿互换同名核心包|
|OpenWrt 25.12.7 armsr/armv8|r4 的 aarch64_generic 在 QEMU Cortex-A53 通过|不外推到全部 ARM64 SoC 或 ImmortalWrt ARM64|
|OpenWrt ARMv7、MIPSLE|r3 的 arm_cortex-a15_neon-vfpv4、mipsel_24kc 虚拟平台通过|仅列历史结果，没有本轮 r4 发布包|
|其他型号、iStoreOS、其他固件版本、opkg|无对应安装验收|不声明兼容|

OpenWrt 从 [25.12.0 起切换到 apk](https://lists.openwrt.org/pipermail/openwrt-announce/2026-March/000081.html)。25.12.7 之前的版本并非全都使用 opkg。当前安装器检查 apk，LuCI 由 apk mkpkg 打包，只有 opkg 的系统不能直接安装。若要支持 24.10 等旧分支，需使用对应 SDK 生成 IPK、适配安装与卸载流程，核对 ucode、rpcd、LuCI、strongSwan、内核模块及 ABI。不要改后缀、强装 apk 或混用软件源。是否支持旧版可单独决定，无须为此阻塞仅面向 apk 的发布范围。

## 二、项目已有与还缺的工程工作

已有 MIT 许可证、C 源码、[核心包 Makefile](../openwrt/Makefile)、[LuCI 打包脚本](../build.sh)、[安装器](../install-v4.sh)、sysupgrade 保留清单、[测试记录](v4-release-test-results.md)和[新手指南](v4-x86-install.md)。

按优先级准备以下内容。这里是提交建议，不代表平台已经批准。

- [ ] **确定正式版本。** 创建可追溯的 4.0.0 源码标签，统一核心、页面、安装器和测试夹具中的版本。核对版本排序和双包配套约束。更新仍面向 v3 的 README、安装入口、发布说明与迁移边界。不要将预览包改名冒充正式包。
- [ ] **形成两个标准源码包。** 当前核心 Makefile 的 Build/Prepare 使用包目录下的 ./src，而本项目 src 在上一级。提交 feed 时改为下载固定源码归档并校验 PKG_HASH，或按目标仓库规范布置源文件。补充维护者、许可证文件、项目 URL 和构建依赖。另写 LuCI 的标准 Makefile，使用目标分支的 luci.mk 或适当的 package.mk，声明核心和全部运行时依赖。保留菜单、ACL、rpcd、init、hotplug、keep.d 和执行权限，排除开发 Python、测试凭据及本地构建目录。
- [ ] **补齐包管理器直接安装的行为。** 商店安装不能依赖用户再执行 install-v4.sh。将必要逻辑迁入可重复运行的安装、卸载钩子或首次启动服务，区分离线构建、升级和卸载。处理 rpcd 注册、swanctl 插件加载、现有 xl2tpd 冲突、CRL 与网络规则恢复、缺失状态保护。卸载时撤回本插件规则，保留用户状态，不误停其他 VPN。
- [ ] **整理发布资产。** 每个目标独立压缩包，包含匹配的两个包、安装说明和校验清单。按发行版、固件版本、ABI 区分文件名，公布可信摘要，建议签名。保留源码归档和变更日志。不得上传私钥、真实配置、备份、管理地址、实验磁盘或整个 dist 目录。
- [ ] **明确已知限制。** 详见[未完成清单](v4-release-test-results.md)。未覆盖的真机、改域重导入、跨架构吊销负测、代理分流及长稳不宣传为通过。商店直装、卸载、升级没有本轮测试证据。

## 三、iStore

按 [iStore 元数据仓库的新插件说明](https://github.com/istoreos/openwrt-app-meta/blob/main/README.md)，优先向 [istoreos-app-hub 的 apps 目录](https://github.com/istoreos/istoreos-app-hub/tree/main/apps)提交源码 PR。参考[新插件模板](https://github.com/istoreos/istoreos-app-hub/blob/main/docs/app-template.md)，先与维护者确认目标 iStoreOS 分支、架构、包格式及元数据由谁补齐。

建议目录布局如下，实际名称以维护者意见为准。

```text
apps/ikev2-manager/
  ikev2-manager-core/
  luci-app-ikev2-manager/
  app-meta-ikev2-manager/
```

1. 以官方模板为准准备源码、LuCI、元数据。按仓库指引预演同步，检查只影响本应用。若维护者代为生成 meta，提供下列字段即可。
2. 准备 META_TITLE、META_DESCRIPTION、META_AUTHOR、META_WEBSITE、META_TUTORIAL、版本、数字修订号和对应英文文案。建议主包使用 luci-app-ikev2-manager，放在 META_DEPENDS 首位。共享 strongSwan、PPP、内核组件由实际软件包声明依赖，避免商店卸载时连带卸载。架构以实际打包范围为准，不能从 LuCI noarch 推导整套应用通用。
3. 准备图标、脱敏页面截图、中文教程、故障反馈入口和权限说明。若未实现自动配置，不填写 META_AUTOCONF 和 META_UCI。iStoreOS 的兼容范围须单独确认，不能直接沿用 ImmortalWrt 的结论。

## 四、ImmortalWrt

建议先向维护者确认是否接受此类 VPN 管理应用及两个包的归属。查看 [packages 贡献指南](https://github.com/immortalwrt/packages/blob/master/CONTRIBUTING.md) 和 [LuCI 贡献指南](https://github.com/immortalwrt/luci/blob/master/CONTRIBUTING.md)。

1. 面向当前开发主分支准备新包，避免向稳定维护分支直接新增软件包。先在 [packages](https://github.com/immortalwrt/packages) 提交核心包，再在 [luci/applications](https://github.com/immortalwrt/luci/tree/master/applications) 提交页面包，两个 PR 互相引用并说明依赖顺序。合并到开发分支不代表自动进入已发布的 25.12.2。
2. 按目标仓库格式写英文提交标题和说明，标题加包名前缀。贡献者本人了解并同意签署要求后用 git commit -s 添加 Signed-off-by。准备维护者姓名与公开邮箱、源码标签、哈希、许可证、构建方法和结果。
3. 将界面硬编码文案整理为 LuCI 可翻译字符串，按目标仓库翻译流程处理。说明 root 权限、RPC 读写边界、密钥存放、日志脱敏、防火墙修改、冲突与卸载策略。附实际证据及未覆盖范围，等维护者评审。

## 五、作者需要准备的资料

- 对外维护者名称、公开邮箱、GitHub 仓库与反馈地址，确认是否持续维护两个 feed 包。
- 首发支持范围。建议先限定有匹配构建的 apk 目标，单独决定是否投入 IPK 适配。
- 正式版本和发布说明、升级与回退策略、可信下载和签名方式。
- 可公开的中英文简介、图标、截图、教程、隐私及权限说明。可用简介为“通过 LuCI 配置 IKEv2、L2TP/IPsec 与 Cisco XAuth，管理设备证书、吊销记录和加密备份”。
- 提交前复核各平台最新模板和目标分支。以上材料不保证收录。
