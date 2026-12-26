> 历史文档。4.0.0-r1 请使用[正式版安装指南](v4-x86-install.md)，不支持直接覆盖旧版。

# 升级与旧补丁迁移 / Upgrades and local patches

## 中文

**官方版本直接升级**。请先在初始化向导下载全量加密备份，单独保存恢复密钥，再按 [README](../README.md#中文使用说明) 运行脚本。安装器检查 APK 校验值和已安装的连接配置生成器。正式配置在路由器的 `/etc/ike-manager/`，软件包不包含这些数据文件。程序升级、固件升级和手动替换软件包是不同操作。刷固件前务必另存备份。

**仅限手工改过 3.3 的用户**。脚本发现 `ike.compat` 已修改时会停止。请勿绕过检查直接执行 apk add。先做可恢复快照，备份 HomeProxy 和独立防火墙文件，安排维护时段并保留本地控制台。旧版加密备份不含代码内的例外规则。

以下入口仅识别一种旧布局。必须有正在使用的 IKEv2 配置、明确的起止地址、第二监听地址、旧客户端参数、两项访问权限和同机 HomeProxy。独立目录应只存放已核对的专用规则文件。导入器读取 input.nft、dstnat.nft、mss.nft、srcnat.nft 和空的 forward.nft，要求 reqid 27103、DNS 重定向、TCP 转发、UDP 标记、限制本机服务及 MSS 规则均匹配。任意自定义脚本、代理策略或 QoS 不会自动迁移。

1. 下载本版安装脚本并对照 Release 中的 SHA256SUMS 检查。先查看文件内容及安装脚本。确认规则目录中的四个有效片段只服务于这个 VPN。
2. 将示例目录换为实际目录。下方命令会执行升级。只在第一次迁移时指定目录。
3. 脚本把识别到的参数写入配置，在 root 私有目录留存旧副本，用注释替换四个旧片段，后续由插件生成规则。检查输出中的备份路径。无法识别的布局需要手动核对，请勿强行继续。
4. 登录 HTTPS LuCI，核对所有高级设置。检查 `fw4 check`、`swanctl --list-pools`，测试公网连接、DNS、代理和断线重拨。重新导出全量加密备份。此后使用普通安装命令。
5. 出错时停止配置变更，保存错误信息。若已写入新文件，请在维护窗口从完整快照恢复并核对最新吊销记录。安装脚本无法回滚所有软件包或固件变化。

## English

**Stock installs** can use the [normal installer](../README.md#english-guide). Download an encrypted backup first and store its key separately. The installer checks the APK digest and checks for local edits to the installed renderer. The package does not ship the data files in `/etc/ike-manager/`. Keep an off-router backup before flashing firmware.

**Locally patched 3.3 only**. If the installer detects changes to `ike.compat`, do not bypass the check with apk add. Take a restorable snapshot, save the HomeProxy configuration and firewall fragments separately, schedule downtime and retain local console access. Old archives do not capture code patches.

The opt-in importer recognizes a specific layout. It requires an active IKEv2 profile with an explicit range, secondary address, legacy client parameters, both access policies and local HomeProxy. The dedicated directory must contain input.nft, dstnat.nft, mss.nft, srcnat.nft and an empty or comments-only forward.nft. It checks reqid 27103, DNS redirect, TCP interception, UDP mark, router input restrictions and MSS rules. Arbitrary scripts, routing policies and QoS are outside this import.

1. Download and verify the installer against SHA256SUMS. Review it and verify that the four active fragments serve only this VPN.
2. Replace the example path below. The command performs the upgrade. Set this variable only once.
3. The importer stores the settings, saves private copies under /root and replaces the four active fragments with comments so the manager owns the new rules. Record the printed backup path. Stop for manual review if the layout is unrecognized.
4. Review the advanced settings in HTTPS LuCI. Run `fw4 check` and `swanctl --list-pools`. Test remote access, DNS, proxy traffic and redial. Export a fresh encrypted backup and use normal upgrades thereafter.
5. On failure, freeze changes and save diagnostics. If necessary, recover the complete snapshot during maintenance and reconcile revocations. The installer cannot roll back every package or firmware change.

```sh
IPSEC_SITE_DIR=/path/to/dedicated-vpn-rules sh /tmp/ipsec-install.sh
```
