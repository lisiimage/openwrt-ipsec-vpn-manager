# 4.0 正式版双包构建和商店对接

维护者请参阅 [iStore 版本检查与更新 PR 流程](istore-update.md)。构建和打包需要 Python 3.9+。

4.0.0-r3 面向提供 apk 的 OpenWrt SDK。版本在 [version.mk](../openwrt/version.mk) 同步定义。无需在路由器安装 Python。目标固件负责提供匹配内核的模块和运行依赖。未承诺 opkg 或任意第三方固件可用。

## 源码包布局

在仓库根目录执行以下命令，输出必须是尚不存在的目录。

```sh
mkdir -p dist
sh tools/export-feed.sh dist/feed-4.0.0-r3
sh tools/export-feed.sh dist/apphub-4.0.0-r3 istore
```

普通目录生成两个独立源码包，每个目录都自带 Makefile、version.mk 与 LICENSE。核心包包含 src 和三个 C 程序的构建规则。LuCI 包包含 files 文件树及安装、升级和卸载钩子。只允许清单列出的文件进入包，新增运行文件时同步更新 [导出脚本](../tools/export-feed.sh)。

- ImmortalWrt 可以分别将两份源码包放入开发环境的 packages 和 luci 源码树做适配。正式贡献前与维护者确认源码托管要求。若需从 Release 取源，用固定标签、PKG_SOURCE_URL 和 PKG_HASH 替代内嵌源码，并按该 feed 补充维护者联系方式。
- iStore 输出目录为 `apps/ikev2-manager/`，包含上述两个包和 `app-meta-ikev2-manager` 草案。元包按 [openwrt-app-meta](https://github.com/istoreos/openwrt-app-meta) 的布局在同步后引用 ../../meta.mk，不加入普通 SDK。仅把 LuCI 主包列为商店依赖。x86_64 是拟提交范围。正式上架前核对图标、教程地址、目标 iStoreOS 及维护者要求。

## 构建前准备

使用与目标发行版、版本、架构一致的干净 Linux SDK，使用非 root 账号。确保 feeds.conf 含 SDK 固定版本的 base、packages、luci。不要用其他发行版的软件源补依赖。在 SDK 目录执行以下命令。

```sh
./scripts/feeds update -a
./scripts/feeds install openssl strongswan xl2tpd luci-base rpcd firewall4 ucode jsonfilter ppp
make defconfig
```

在项目根目录设置 SDK 和独立输出目录。构建会更改专用 SDK 的 .config，并短暂使用 package/ike-manager-local。请勿与其他任务并用同一 SDK。

```sh
SDK=/absolute/path/to/sdk OUT_DIR="$PWD/dist/4.0.0/x86_64" JOBS=2 sh build.sh
```

产物包含两个 APK、install-v4.sh 和 SHA256SUMS。不同固件不要写入同一输出目录。页面包是 noarch，但安装要求核心版本一致。构建只打包应用，仍需目标固件仓库提供依赖。

## 发布打包

4.0.0-r3 以 OpenWrt 25.12.7 SDK 构建为准。针对 x86/64、armsr/armv8、bcm27xx/bcm2711、armsr/armv7 和 malta/le 使用独立 SDK，分别将 OUT_DIR 设为 dist/4.0.0 下的 x86_64、aarch64_generic、aarch64_cortex-a72、arm_cortex-a15_neon-vfpv4 和 mipsel_24kc 目录。每个目录要保留 build.sh 的原始输出。打包后每个 ABI 只对应一个压缩包。树莓派 4B 的核心包必须用 bcm2711 SDK 编译，使用 SDK 的 `apk adbdump` 核对架构为 `aarch64_cortex-a72`，在 OpenWrt 25.12.7 实机验证。NanoPi 三款复用 aarch64_generic。其余四个 QEMU 目标将相同字节的压缩包分别放入 OpenWrt 25.12.7 和 ImmortalWrt 25.12.2 隔离实例，按[验证记录](v4-release-test-results.md)完成双端安装、卸载和重装。软件源必须与各自固件匹配。

脚本会生成 install.sh 和 SHA256SUMS。下列 Python 测试模拟下载与 apk，不能代替来宾验证。输出目录须不存在。

```sh
PATH="$SDK/staging_dir/host/bin:$PATH" sh tools/bundle-release.sh dist/4.0.0 dist/release-4.0.0-r3
python3 tests/release_installer.py dist/release-4.0.0-r3
python3 tests/package_hooks.py
```

重新打包后压缩包摘要可能改变，需同步更新仓库 install.sh、教程和校验清单。已发布的固定版本不可原地替换。

## 安装与维护

在已收录两个包的商店和 feed 中直接安装 luci-app-ikev2-manager，由包管理器解析核心和其他依赖。手动安装时，先按可信清单核验两个包和安装脚本，在文件所在目录执行 `sh install-v4.sh 核心包摘要 页面包摘要`，替换两个摘要。见[正式包安装](v4-x86-install.md)。

安装时会启用 swanctl 并刷新 rpcd，LuCI 可能需要重新登录。安装器不自动重启正在使用的 strongSwan，也不替用户停用独立 xl2tpd。若要使用 L2TP，先确认没有其他业务占用 UDP 1701，再通过初始化向导确认接管，或手动释放空闲默认实例。已配置的独立实例需由管理员安排迁移。

若出现残留身份文件、CRL 未加载、旧插件未激活或网络接口不匹配，请先排除原因。保留两份 JSON，切勿通过删除管理目录绕过检查。包文件已装好时可运行以下命令重新执行激活流程。

```sh
/usr/libexec/ike-manager/package install
ubus list | grep '^ike[.]'
```

卸载前导出加密备份。可使用包管理器移除 LuCI 包，手动安装两包的用户也可用匹配版本的 `sh install-v4.sh remove`。卸载清理托管连接、规则、运行凭据和临时传输，保留 /etc/ike-manager 下的状态。卸载后仍需保护这些数据。升级不执行退役操作。不要将这些命令用于生产系统的无人值守升级。

## r5 历史工程验证

本节只验证包构建与安装生命周期，未重启[已结项的发布测试](v4-release-test-results.md)。r4 与 r5 的压缩包、安装脚本、SHA-256 不可混用。

- 本地执行 `python3 tests/package_hooks.py`，7 项通过。覆盖源码目录及权限、运行文件排除清单、离线根目录、升级保护、状态缺失、凭据刷新、冲突、RPC 超时、重装和清理失败处理。模拟结果不能替代实际包管理器行为。
- OpenWrt 25.12.7 x86_64 使用固定版本的 base、packages、luci feeds。SDK 的 apk 元数据中，核心为 x86_64，依赖 libc 和 libopenssl3。页面为 noarch，严格依赖 ikev2-manager-core=4.0.0_pre4-r5。包内有安装、升级、删除的前后脚本。
- 在无物理端口的独立来宾直接用 apk 安装，64/64。创建测试身份并签发设备后，分别验证只删页面、删除双包、保留状态重装和 r4 → r5 包升级。最终构建复核时将共享依赖显式保留在 apk world。升级和卸载均返回 0，卸载后地址池规则、托管连接和托管 PEM 数均为 0，两个 JSON 摘要不变。重装后恢复三个 RPC、原设备、一个 im-v2 连接、四个 PEM 和 11 行地址池规则。两项独立服务的 PID 未变化。没有测试全部上游依赖的自动删除策略。
- ImmortalWrt 25.12.2 x86_64 使用独立 SDK 构建，在独立来宾直接安装 55/55，退出 0。签发 AppHub5 后显式保留共享依赖，卸载两个包并重装，均退出 0。卸载后托管地址池规则、im-v2 连接与 PEM 文件数均为 0。重装后分别恢复为 11、1、4，原设备可见，三个 RPC 齐全。两份 JSON 摘要与 charon、xl2tpd 进程号全程不变。此平台未复测 r4 到 r5 的升级。
- 两套 SDK 配置时都报告过上游 libcurl 和 LIBCURL_LDAP 递归依赖。OpenWrt 的预备构建在放入本项目之前也有此诊断。没有修改上游 feeds 或忽略应用包的编译失败。
- 不在本轮范围内的内容包括 iStoreOS 商店前端、云端 CI、第三方审核、opkg、跨架构与全量端到端回归。本地包未作正式发布签名，不要将 SDK 自用签名当作官方信任凭据。
