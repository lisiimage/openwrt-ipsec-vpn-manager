# 一套源码，三个发布渠道

[候选版验证记录](shared-tests.md) · [iStore 投稿进度](istore-submission-progress.md)

## 日常维护

只在下表左列修改业务逻辑。打包产物和历史投稿目录不作为开发入口。

| 唯一源码 | 用途 |
|---|---|
| `root/www/luci-static/resources/` | 四个页面和共用错误翻译模块 |
| `root/usr/libexec/`、`root/etc/`、`root/lib/`、`root/usr/share/` | RPC、ucode、服务、升级钩子、菜单和权限 |
| `src/` | 核心程序，已吸收 App Hub 的 [Linux UAPI 修复](https://github.com/istoreos/istoreos-app-hub/commit/22d0b2e9) 和 [OpenSSL 修复](https://github.com/istoreos/istoreos-app-hub/commit/de3ebdc9) |
| `po/templates/`、`po/zh_Hans/` | 英文消息模板及简体中文翻译 |
| `openwrt/version.mk` | 已发布基线。候选版本只在构建时写入临时检出 |

新增文件时更新 [导出清单](../tools/export-feed.sh)。仅清单内的文件会进入运行包。不要复制整个 root，里面还保留了回归测试使用的旧版参考程序。

- GitHub 和 iStore 使用同一份 JS、服务脚本和核心源码。LuCI 包编译并安装中文 LMO。iStore 独有元包、桌面入口、图标及注册钩子。
- [ImmortalWrt 导出器](../tools/immortal.py) 复用普通包文件，将 www 转成 htdocs，其余安装文件转成 root。只保留[核心](../openwrt/immortalwrt/core.mk.in)和 [LuCI](../openwrt/immortalwrt/luci.mk.in) 两个配方模板。LuCI 提供 POT，保留上游已有 PO，不向翻译文件写入中文。中文覆盖率取决于上游 Weblate，不能以本项目翻译数量替代。

## 版本和试构建

当前公开版本为 v4.0.0-r3。App Hub 的核心、LuCI、元包已分别到 r5、r3、r6，ImmortalWrt LuCI PR 已到 4.0.1-r1。因此本次用 **v4.0.2-r7** 试构建。不能再用 4.0.0-r7 覆盖较新的 LuCI。提交前重新确认两个上游的版本和提交号，修订号须比 App Hub 元包加一。对外标签含 v，包版本去掉 v。

1. 在 [VPN build and release](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/workflows/release.yml) 选择 main，填写标签，**确认栏留空**。验证五个 ABI、安装脚本、校验码、中文资源及 iStore x86_64 页面包。下载 tested 检查差异和安装包。
2. 在 [ImmortalWrt review only](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/workflows/immortal.yml) 填同一标签。未发布时不要勾选 published。此流程只读，使用 main 提交归档和真实摘要，验证归档内核心源文件，基于现有 PR 最新提交生成增量补丁，检查可应用性，再用 ImmortalWrt 25.12.2 x86_64 SDK 编译。预演补丁引用提交号，禁止直接投稿。
3. 查看 [Linux 后端回归](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/workflows/backend.yml)。改动前端或翻译后检查两种语言下的向导、管理页面和错误消息。在隔离设备上核验旧版升级、证书和设置保留、L2TP 接管、失败回滚、重启和 VPN 通信。记录设备、固件和包摘要。SDK 与模拟测试不能替代设备验证。

## 正式发布以后

仅收到明确发布决定后才按 [iStore 发版说明](istore-update.md) 操作。正式发布会重新编译。GitHub Release 成功后，iStore 走草稿 PR 流程，ImmortalWrt 只生成审核材料。若后者失败，在独立工作流选 published 并输入已发布标签重试，勿重新发版。

下载 immortal-review，查看 packages.md、luci.md、对应 patch 和 SDK-SHA256SUMS。草稿列出的基准 SHA 必须与准备更新的分支相符。核对补丁是否保留上游独有文件，结合实际测试补充中英文说明、设备信息及 AI 使用范围。当前两个 PR 均未合并，分别对应 [packages #2039](https://github.com/immortalwrt/packages/pull/2039) 和 [LuCI #757](https://github.com/immortalwrt/luci/pull/757)。若已合并，导出器改用上游 master。未合并而关闭时停止并复核。

本人逐项审阅并签署，确认后才可更新已有分支。核心包可用后再将 LuCI 草稿转为正式评审。自动化不替人签署、不推送 ImmortalWrt 分支、不创建或更新其 PR。参见 [packages AI 规范](https://github.com/immortalwrt/packages/blob/master/AI_POLICY.md) 与 [LuCI 投稿要求](https://github.com/immortalwrt/luci/blob/master/.github/pull_request_template.md)。
