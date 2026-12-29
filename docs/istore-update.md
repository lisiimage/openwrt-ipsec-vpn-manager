# GitHub Actions 发版与 iStore 更新

在 [VPN build and release](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/workflows/release.yml) 选择 Run workflow，分支选 main。填一个版本号即可，例子为 v4.0.0-r7。确认栏留空只做试构建。普通推送和 PR 只运行检查。

GitHub 标签去掉开头的 v，就是核心、LuCI、iStore 元包和安装脚本共同使用的版本。唯一历史例外是已发布的 v4.0.0-r3 对应商店元包 r4。按 [App Hub 规则](https://github.com/istoreos/istoreos-app-hub/blob/main/AGENTS.md#app-update-notifications)，上游后来单独修复核心包至 r5、元包至 r6，下一个修订号为 r7，此后每次加一，即使改变主版本也继续递增。无需提前编辑版本文件。

试构建会在临时目录更新版本，核对商店上游，使用固定 SHA256 的 OpenWrt 25.12.7 SDK 编译五种架构，生成校验文件和安装脚本，模拟安装并更新 README 和安装教程。成功后从运行页面下载 tested，内含 assets 和源码差异 release.patch。试构建不会创建标签、发布、推送代码或提交 PR。模拟测试无法替代设备验证。

本地离线检查用 python3 tools/istore.py check。正式候选版可追加 --upstream 检查上游；在已发布版本运行会被拒绝。构建机需要 Python 3.9+。ImmortalWrt 的独立上游包不随此流程修改。
