# iStoreOS 投稿进度

首轮目标为 iStoreOS 25.12、x86_64、APK。维护者为 Lisiimage <lisiimage@gmail.com>，GitHub 为 lisiimage，负责应用及其软件包的后续维护。商店使用自定义图标，桌面沿用通用图标。三个渠道共用[主项目源码](shared-release.md)。

## 2026-12-29 · 首次投稿已合并

[App Hub PR #13](https://github.com/istoreos/istoreos-app-hub/pull/13) 于 2026-12-28 合并。下文“待评审”描述的是当时状态。合并后，维护者又调整了 [Linux 系统调用](https://github.com/istoreos/istoreos-app-hub/commit/22d0b2e9) 和 [OpenSSL 兼容性](https://github.com/istoreos/istoreos-app-hub/commit/de3ebdc9)。当前 App Hub 源码的核心包、LuCI 和元包分别为 4.0.0-r5、r3 和 r6。公开商店是否已提供相应更新，需另查商店索引和设备端升级结果。

下一版按 [GitHub Actions 与 iStore 更新指南](istore-update.md) 操作，无需重新申请上架。发布后检查自动创建的草稿 PR，复核版本、兼容性补丁、国际化资源和测试结果，再转为正式评审。合并后在设备上核对商店版本、升级结果和中英文界面。

## 2026-12-27 · CA 修复同步

[App Hub #13](https://github.com/istoreos/istoreos-app-hub/pull/13) 已更新至 [6a6e893](https://github.com/lisiimage/istoreos-app-hub/commit/6a6e893eb834e38c6f447e6c4c4b56f79b72e6c6)，仍待评审。下文的实验 r2 仅为早期升级测试。

在 iStoreOS x86_64 测试盘副本中使用隔离签名源，通过商店 HTTPS 升级接口将核心和 LuCI 从 4.0.0-r1 升至 r2，元包从 r2 升至 r3。任务退出码为 0，重新登录后商店显示 release 3。state.json 和 compat.json 的 SHA-256 均未变化，ready 及三个 RPC status 通过。公共商店收录待验。

## 历史步骤

| 步骤 | 状态 | 记录 |
|---|---|---|
| 确认维护者和验收范围 | 完成 | 首轮覆盖商店安装、升级、卸载及重装。 |
| 检查隔离宿主 | 完成 | Linux Management 确认 PVE 可运行 x86_64 QEMU。计划使用独立磁盘及用户态网络，禁止接入生产网桥。宿主根卷约 8.5 GiB 可用，大型构建目录应使用数据盘。 |
| 固定固件和验证摘要 | 完成 | iStoreOS 25.12.5-2026092410 x86/64 镜像经 SHA-256 校验并启动。来宾为内核 6.12.94、apk 3.0.5、luci-app-store 0.2.1-r1。 |
| 生成 App Hub 导出并预演映射 | 完成 | App Hub `d09b6108efd5c9a9d2dc34832f1a29428dfaa89e`，对两个实际目标仓库的临时检出执行 push dry-run，3 次 rsync、0 警告。 |
| 构建候选包及升级包 | 完成 | OpenWrt 25.12.2 x86/64 SDK 产出两组三包 APK 和分别签名的测试索引。r2 仅递增临时配方的包修订号，用于升级验证。 |
| 商店生命周期验收 | 通过 | 隔离签名测试源可查询三个候选包。使用固件自带 iStore HTTPS 接口完成安装、升级、卸载和重装。 |
| 投稿材料与提交 | 已提交，待评审 | 项目主分支已公开教程、截图和修复。App Hub [PR #13](https://github.com/istoreos/istoreos-app-hub/pull/13) 已开启。公共目录搜索待发布后验收。 |

## 验收记录

1. 选用有公开 SHA-256 的 [25.12.5-2026092410 x86_64 UEFI 镜像](https://sourceforge.net/projects/istoreos/files/iStoreOS/x86_64_efi/istoreos-25.12.5-2026092410-x86-64-squashfs-combined-efi.img.gz/download)。镜像与构建使用 Linux Management 在数据盘的独立实验目录运行。
2. App Hub 同步配置以配置文件所在目录解析本地路径。首次预演发现路径偏差，把独立配置移到临时 Hub 根目录后重跑。macOS 自带 make 无法解析当前 App Hub Makefile，按相同参数直接调用 Go 编译的 `syncapps`。预演覆盖 `openwrt-app-actions/applications/ikev2-manager-core`、`openwrt-app-actions/applications/luci-app-ikev2-manager`、`openwrt-app-meta/applications/app-meta-ikev2-manager`，未启用删除。
3. 实际目标仓库为 `openwrt-app-actions@a9e85b35cb33ab3cc18039e6f648f1b2c0ae00d6` 和 `openwrt-app-meta@058d126771ac93248e23050ab6f3c7a81c728616`。Linux 宿主运行 App Hub 原有应用注册套件，10 项通过。该套件覆盖上游原有应用，本应用桌面注册仍需使用候选包验收。
4. 按 [iStore x86_64 构建环境配置](https://github.com/linkease/openwrt-app-actions/blob/main/.github/workflows/x64.env) 准备 OpenWrt 25.12.2 x86/64 SDK，测试包使用官方 App Meta 的 `meta.mk`。固件软件源依赖仍需在来宾内实际解析。
5. 固件整包下载遇到超时，分段拼接后校验通过，SHA-256 为 `98c2f525101329627b1f075ce58bfc829045d06416bc3135fe090d6820d5ac18`。镜像原始虚拟尺寸约 2.38 GiB，首次使用 2 GiB 覆盖层导致根分区不可见。改用与原镜像等大的覆盖层和 SATA 启动。来宾使用 QEMU 用户态网络，管理端口只绑定宿主回环地址。
6. 原生固件源与 iStore 索引更新成功，已验证 strongSwan swanctl、nft xfrm 内核模块、xl2tpd 和 PPP L2TP 依赖可见。通过 HTTPS 登入测试来宾的 LuCI，商店 token 接口返回 200，候选应用初始为未安装。项目 `tests/package_hooks.py` 8 项通过，含本应用模拟桌面登记、升级与清理。
7. SDK 归档 SHA-256 为 `4abb32a6dd05f80c24fc1a487a94b1f5f0a5d4cd560ff3dd8c1bf77793a2d5dc`。源码基线为 `9edf70ec82d705e37d54f6b575892dbf68a8a095`。构建准备时修正实验目录的遍历权限，复用宿主已有的构建工具依赖。完整依赖构建触发 SDK 打包无关内核模块，改为定向构建 OpenSSL 与应用包，运行依赖仍由来宾原生仓库解析。
8. 来宾原生源可查到 LuCI 包声明的全部 40 项外部依赖。SDK 包扫描发现元包配方缺少上游惯用的 `call BuildPackage` 标记，因此被跳过。已在 `openwrt/istore.mk` 与远端候选配方补齐，并在现有打包测试加入断言。正式 APK 构建产物及商店交易另行验收。
9. 恢复进度后核对隔离来宾仍可访问，尚未安装候选包。定向 OpenSSL 构建停在 devcrypto 缺少开发头文件。以同一 SDK 中 cryptodev-linux 1.14 配方的固定源码及哈希校验归档，补齐目标暂存区的头文件后重试，来宾软件源保持原配置。
10. 核心、LuCI、元包均完成 4.0.0-r1 和实验 4.0.0-r2 构建。两组签名索引各收录 3 个包。签名工具第一次处理未签名输入时失败，已从 SDK 重新取完整产物，再签名并重建索引。仓库只通过隔离实验的宿主回环端口提供给来宾，验收使用来宾的 iStore HTTPS 接口。
11. **首装通过。** 测试源列出三个 r1 包。调用 iStore 安装接口，后台任务退出 0，安装三个应用包及所需依赖。三个 RPC 和原生助手就绪，软件中心元数据和新旧桌面注册软链接均存在。安装刷新 rpcd，使验收脚本的旧 LuCI 会话返回 403。重新登录后应用入口返回 200，商店状态为已安装。用测试域名初始化，确认 IKEv2 配置已加载，记录状态与配置文件摘要。
12. **升级通过。** 切换到 r2 签名索引，iStore 升级任务退出 0。核心、LuCI 和元包均为 r2，LuCI 入口返回 200，三个 RPC 及桌面登记正常。状态与配置文件摘要一致，IKEv2 配置仍已加载。
13. **卸载通过。** 将 strongSwan swanctl 标记为独立安装后，通过 iStore 卸载。后台任务退出 0，三个应用包、菜单、RPC 文件、元数据、两条桌面注册链接和受管 swanctl 配置均已移除。独立安装的 strongSwan swanctl 与系统 firewall4 仍在。两份保留文件摘要一致，商店状态为未安装。
14. **重装通过。** 通过 iStore 重装 r2，任务退出 0。三个包、RPC、元数据和链接恢复，LuCI 入口返回 200。两份保留文件摘要一致，IKEv2 配置恢复加载。
15. 复核结果保存至 `final-verification.log`。结束隔离来宾与回环测试源，确认验收所用四个宿主回环端口均已关闭，保留实验磁盘与日志供复查。

## 验收产物

| 测试源版本 | 签名 APK 索引 SHA-256 |
|---|---|
| 4.0.0-r1 | `0a668357b1912fa3fad0da9955e5103f3e1a9cb9480670dbd64507f704ab2adc` |
| 4.0.0-r2 | `479659c9253842bad9d0c1bdea996ef7b0648ac0f76c36cd139eeda7c398d60a` |

包摘要见隔离实验档案中的 `r1.sha256` 与 `r2.sha256`，构建日志见 `build/recover.log`、`build/r1-rebuild.log` 和 `build/r2.log`，商店事务见 `install-r1.log`、`upgrade-r2.log`、`remove-r2.log` 和 `reinstall-r2.log`。

## 桌面与隧道补验

16. 从已验收磁盘创建独立写入层。管理使用宿主回环转发，WAN 实验桥只连接来宾 TAP 和客户端命名空间 veth，LAN 靶机使用来宾内第二个命名空间。没有连接生产网桥。
17. 在 iStore「已安装」点击「打开」，实际进入 `VPN → IPsec VPN 管理`。截图取自 iStoreOS 25.12.5 实际页面。继续检查另行提供的 LinkEaseFull 桌面。
18. **IKEv2 客户端隧道通过。** 在来宾签发临时设备证书 `Lab-IKEv2`，用 Debian strongSwan 5.9.8 独立客户端导入。校验服务器身份 `vpn.example.test`，获得虚拟地址 `10.218.12.1`，CHILD_SA 使用 ESP AES-GCM-256。首次握手成功但转发无回包，定位为实验 WAN 切换后缺少默认路由。补上隔离 WAN 的路由后，客户端到实验 LAN 靶机 `192.168.101.222` 的 ICMP 3 发 3 收，路由器两向 ESP 计数均增长。证据见 `client-test-lan.log`、`tunnel-data-plane.log`。本轮客户端使用静态实验地址，DNS 自动配置未验收。
19. 从已校验的固件和 iStore 软件源取 LinkEaseFull APK，离线安装到同一 iStoreOS 来宾。LinkEaseFull 3.1.0~8664-r3、桌面资源 0.1.43-r1 和嵌入包 1.2.0-r1 启动成功。初次桌面加载跳过应用清单，日志为 `missing staticRoot`。补入仅含公开注册清单的资源目录后，桌面出现通用图标，双击打开内嵌 LuCI，显示初始化、IKEv2 和兼容模式三个标签。
20. 实测发现 IKE 身份以 `CN=Lab-IKEv2` 返回，证书表原先按裸设备名匹配，显示离线。加入两种身份格式的精确匹配及 UI 回归断言。项目 UI 测试和 8 项打包测试通过。将清单、会话显示和商店教程链接一起纳入新的 r1 投稿候选，原已发布归档和上一轮实验 r2 不变。
21. 对 App Hub `d09b6108efd5c9a9d2dc34832f1a29428dfaa89e` 生成仅含应用三包目录及一项 `syncapps.yaml` 新映射的补丁。向两个临时目标仓库重新试跑，3 次 rsync、0 警告。补丁通过空白检查和反向应用检查，位于 `dist/istore-submission/app-hub.patch`。
22. 将重新打包的候选经厂商 iStore 安装接口重装到来宾。WAN 实验桥无公网出站，初次重装因商店尝试读取公网索引失败。使用原厂签名索引取得相同版本依赖，在实验机添加离线签名索引后重试，后台退出 0，三个 r1 包安装完成，HTTPS LuCI 返回 200，状态与配置摘要一致。最终候选三包索引 SHA-256 为 `13da3a9eec2ac81fb6d7b87b14b5541319bf9fb0ffc779ba25a1e3d64fb5cd17`。记录见 `review-r1.sha256` 和 `review-install-offline.log`。
23. **最终候选桌面与 IKEv2 复验通过。** 双击桌面图标打开管理窗口。在线设备及其证书行都显示在线。独立客户端重连，实验 LAN 再次 3 发 3 收，两向 ESP 各 252 字节。记录见 `client-final.log` 和 `client-sa-final.log`。
24. 归档三张浏览器实拍截图、[商店安装教程](istore-install.md)、`dist/istore-submission/PR.md` 和 `sync-dry-run.log`。截图只使用实验地址、临时设备身份和证书，没有真实凭据。桌面使用通用图标，尚未发布的商店卡片显示目录图片占位。App Hub 补丁另在干净基线上通过 `git apply --check`。公开项目主分支需先包含教程和截图，再确认 PR 中的公开链接可访问。公共目录搜索待发布后验收。ImmortalWrt 投稿未动。
25. 停止客户端和 iStoreOS 来宾，移除本轮独立网络命名空间、虚拟接口和桥，确认四个验收回环端口均已关闭。保留实验写入层与日志。最终重装所用的候选加固件依赖离线索引 SHA-256 为 `e72384243cbcea606fec1b6f5bd77a142a8c07c9f254dc1696668c2994c13b02`。

## 公开发布与投稿

26. 从公开项目 `main` 的 `9edf70ec82d705e37d54f6b575892dbf68a8a095` 干净检出。将三项验收修复、回归检查、教程、脱敏截图和投稿记录加入发布提交。公共目录验收仍待 App Hub 审核与发布。
27. 在干净检出运行 8 项打包测试和 UI 回归测试，均通过。修复和资料已推送至项目 `main`。[发布提交 7c3d6c7](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/commit/7c3d6c74e685a1c5c56ecefcdb1fe95451efa961)
28. 以未认证 HTTP 请求核对商店教程、进度文档与三张截图。五个 GitHub 页面均返回 200，对应原始文件与发布提交中的内容逐字节一致。
29. 在 App Hub `d09b6108efd5c9a9d2dc34832f1a29428dfaa89e` 应用候选补丁，并将三个包目录与公开项目重新导出的结果逐文件核对一致。将候选提交 `3a9fa00e1a15785835e15b4a044abfe16bc6b1a6` 推至 fork 的 `add-ikev2-manager` 分支。
30. 向 App Hub `main` 发起正式 PR，附公开教程、截图、验收范围和同步目标。GitHub 已确认 PR 为开放状态，待维护者评审。[App Hub PR #13](https://github.com/istoreos/istoreos-app-hub/pull/13)
31. 修复 iStore「已安装」卡片缺图。该页面读取本机 `/luci-static/resources/app-icons/ikev2-manager.png`。在元包加入 256 × 256、13,995 字节的原创 PNG，并把元包修订号从 r1 提升到 r2。LinkEaseFull 桌面仍使用其通用图标。
32. 在隔离 iStoreOS 升级元包到 r2，确认 HTTPS 图标资源返回 200、内容与源码 PNG 一致，浏览器成功解码为 256 × 256。重新实拍 iStore 卡片并替换教程截图。公共目录未发布，远端目录图标仍待上架后验证。
33. 图标和新截图已发布到项目主分支，公开截图下载内容与实拍文件一致。元包图标与修订号已推送到原 PR 分支，GitHub 确认 PR 仍为开放状态。[项目修复 b4f0423](https://github.com/lisiimage/openwrt-ipsec-vpn-manager/commit/b4f0423) · [App Hub 图标提交 e535dc2](https://github.com/istoreos/istoreos-app-hub/pull/13/commits/e535dc2b2de997b907a8b8b11dc501c9a3255604)
