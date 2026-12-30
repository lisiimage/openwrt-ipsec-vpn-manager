# GitHub Actions 发版与 iStore 更新

在 [VPN build and release](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/workflows/release.yml) 选择 Run workflow，分支选 main。填一个版本号即可，例子为 v4.0.2-r7。确认栏留空只做试构建。普通推送和 PR 只运行检查。

GitHub 标签去掉开头的 v，就是核心、LuCI、iStore 元包和安装脚本共同使用的版本。最初发布的 v4.0.0-r3 对应商店元包 r4。按 [App Hub 规则](https://github.com/istoreos/istoreos-app-hub/blob/main/AGENTS.md#app-update-notifications)，上游后来单独修复核心包至 r5、元包至 r6，下一个修订号为 r7，此后每次加一，即使改变主版本也继续递增。无需提前编辑版本文件。

## 共用源码与候选版本

详见[三个渠道维护说明](shared-release.md)。ImmortalWrt 现有 LuCI 投稿已到 4.0.1-r1，所以本次选用 4.0.2-r7。主项目、iStore 和 ImmortalWrt 使用同一套界面和后端。ImmortalWrt 的翻译仍走 Weblate。正式发布后生成其审核补丁，不会直接提交。

[凭据检查](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/actions/runs/52525805324) 已通过，未实际推送分支或创建 PR。首次投稿与上游修复见[投稿记录](istore-submission-progress.md)。

试构建会在临时目录更新版本，核对商店上游，使用固定 SHA256 的 OpenWrt 25.12.7 SDK 编译五种架构，生成校验文件和安装脚本，模拟安装并更新 README 和安装教程。成功后从运行页面下载 tested，内含 assets 和源码差异 release.patch。试构建不会创建标签、发布、推送代码或提交 PR。模拟测试无法替代设备验证。

本地离线检查用 python3 tools/istore.py check。正式候选版可追加 --upstream 检查上游；在已发布版本运行会被拒绝。构建机需要 Python 3.9+。ImmortalWrt 的独立上游包不随此流程修改。

## 正式发布与商店申请

只有决定发布时，才在确认栏填写 `PUBLISH`、一个空格和同一完整标签。正式运行会重新构建，检查 main 未变化、标签不存在、安装脚本和校验码匹配，生成提交摘要，推送版本提交与标签，上传草稿附件，再将 GitHub Release 公开。如果已经推送标签后上传失败，检查远端标签和草稿，手工补齐缺失附件，禁止覆盖现有标签。

发布成功后，工作流从正式标签准备 iStore 更新，保留 App Hub 对旧版 OpenSSL 和 Linux UAPI 的兼容补丁。两项修复已并入主项目，不再在打包后替换源码。工作流上传 istore-review，包含 update.patch、title.txt 和 PR.md。凭据缺失时保留补丁并标记商店任务失败。可在最新 App Hub main 的干净副本运行 git apply --index 检查并应用补丁，再向上游申请合并。

若要自动发起草稿 PR，须在本仓库 Actions secrets 中配置 ISTORE_PR_TOKEN，能够向 lisiimage/istoreos-app-hub 的新分支推送并向 istoreos/istoreos-app-hub 创建 PR。请勿把令牌写入仓库。审核与商店发布由上游执行。商店步骤失败不会撤销已公开的 GitHub 版本，可用以下命令单独重新准备。

```sh
python3 tools/istore.py prepare "$TAG" "dist/istore-$TAG" --tests "$TEST_RESULTS"
```


## 检查 iStore 凭据

在 GitHub Actions secrets 中保存专用的 classic PAT，仅选 public_repo，名称为 ISTORE_PR_TOKEN。此权限可以写入账号有权修改的公开仓库，请设置到期时间并定期轮换。不要复用日常登录令牌。

在 Actions 选择 iStore credential check，使用 main 运行。检查只读取身份、令牌范围、fork 权限和上游可见性，不会创建分支、PR 或版本。上游是否接受 PR 仍以实际提交为准。

若正式发布后的商店任务失败，修正凭据后在原运行页面选择 Re-run failed jobs。已有同名开放 PR 时跳过，已推送同名分支时核对内容，不会强推。
