# 4.0 正式发布与软件仓库提交清单

**当前状态**　[4.0.0-r1](release.md) 提供五种 apk 构建，见[平台表](v4-x86-install.md)。iStore 与 ImmortalWrt 尚未提交。参阅[上架材料、权限说明和 PR 草稿](v4-submission.md)。

## 一、先确定对外承诺

|对象|现有证据|建议表述|
|---|---|---|
|OpenWrt 25.12.7 x86_64、ImmortalWrt 25.12.2 x86_64|r4 安装与冷启动通过，r5 各自 SDK 构建，虚拟机直装、卸载与重装通过|仅列对应固件版本，勿互换同名核心包|
|OpenWrt 25.12.7 armsr/armv8|正式版 aarch64_generic 在 QEMU Cortex-A53 安装、卸载及重装通过|不外推到全部 ARM64 SoC 或 ImmortalWrt ARM64|
|OpenWrt ARMv7、MIPSLE|正式版 arm_cortex-a15_neon-vfpv4、mipsel_24kc 安装、卸载及重装通过|仅支持 25.12.7 armsr/armv7 和 malta/le|
|其他型号、iStoreOS、其他固件版本、opkg|无对应安装验收|不声明兼容|

OpenWrt 从 [25.12.0 起切换到 apk](https://lists.openwrt.org/pipermail/openwrt-announce/2026-March/000081.html)。25.12.7 之前的版本并非全都使用 opkg。当前安装器检查 apk，两个包由 SDK 构建，只有 opkg 的系统不能直接安装。若要支持 24.10 等旧分支，需使用对应 SDK 生成 IPK、适配安装与卸载流程，核对 ucode、rpcd、LuCI、strongSwan、内核模块及 ABI。不要改后缀、强装 apk 或混用软件源。是否支持旧版可单独决定，无须为此阻塞仅面向 apk 的发布范围。

## 二、项目已有与还缺的工程工作

已有 MIT 许可证、C 源码、[核心包 Makefile](../openwrt/Makefile)、[LuCI 打包脚本](../build.sh)、[安装器](../install-v4.sh)、sysupgrade 保留清单、[测试记录](v4-release-test-results.md)和[新手指南](v4-x86-install.md)。

以下勾选项为本项目已完成的工作，商店验收另计。

- [x] **正式版本。** v4.0.0-r1 对应两个包、安装器和测试夹具。apk version -t 确认 4.0.0_pre4-r5 排在 4.0.0-r1 之前。版本排序不代表支持原地迁移。
- [x] **形成两个标准源码包。** r5 的 [导出工具](../tools/export-feed.sh) 生成独立的核心与 LuCI 包目录，含版本、许可证、源码、安装权限及依赖信息。另有 iStore 模板。正式贡献前补充作者认可的公开联系邮箱，确认是否按目标仓库要求改用版本归档加固定哈希。
- [x] **包管理器直装、升级与卸载。** 安装激活与卸载退役由包钩子调用，包含离线根目录保护、CRL 刷新、RPC 等待、共享服务冲突检查及保留状态。具体平台证据见 r5 验证记录。
- [x] **发布资产。** 按发行版分别打包，提供安装器、SHA256SUMS、标签源码与[安装教程](v4-x86-install.md)。无独立发布签名。
- [x] **明确已知限制。** 详见[未完成清单](v4-release-test-results.md)。未覆盖的真机、改域重导入、跨架构吊销负测、代理分流及长稳不宣传为通过。apk 直接操作的证据不涵盖商店前端、iStoreOS 及第三方 feed 集成。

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

## 五、仍需完成

- iStore 的本地空目录同步预演已完成。还需核对目标分支、实际映射、依赖与包格式，在 iStoreOS 完成商店生命周期验收。如目标仅支持 opkg，需另做 IPK。
- ImmortalWrt 仍需整理 LuCI 翻译、在当前开发树编译两个包并复核运行行为，按维护者反馈调整源码引用和 PR 顺序。项目 Release 不能替代上述审核。

## 六、作者提供

1. 允许公开的维护者真实姓名和有效邮箱（LuCI 不接受 GitHub noreply 地址），以及是否负责两个包的后续维护。
2. 贡献者本人审阅改动、如实披露 AI 辅助范围，确认 DCO 并为实际提交签署 Signed-off-by。不要发送令牌或签名私钥。
3. 如有指定品牌图标或指定的 iStoreOS 版本，请提供可分发的图标和版本信息。若需要独立签名，提供公开验证方式并在自己的签名环境操作。
