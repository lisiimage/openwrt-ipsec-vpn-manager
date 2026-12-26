> 历史文档。4.0.0-r1 请使用[正式版安装指南](v4-x86-install.md)，不支持直接覆盖旧版。

# Offline NSS migration / NSS 离线迁移

## 中文

本工具用于一次性迁移。只在隔离的离线副本上操作。不要把生产数据库、证书、密码、备份或生成的文件提交到 Git。

1. 停止旧端签发和吊销，获取一致的 NSS SQL 目录副本与最新的、签名有效的完整 CRL。另行记录 CA SHA-256、服务器域名、设备清单、序列号及已吊销记录。请勿同时运行两个签发端。
2. 在可信的离线主机安装 Python 3.11+、cryptography 46、certutil 和 pk12util。默认 CA 昵称为 IKEv2 VPN CA。服务器昵称须为域名，客户端昵称须匹配 CN。若源库有其他条目，请先核对，工具不会猜测身份。数据库密码用 --pin-file 指定受限文件。无可导出私钥的客户端须逐个指定 --public-only 昵称。
3. 按下方示例转换。输出包含明文私钥，应在受保护的临时目录生成。通过安全介质传输至尚未初始化的目标路由器，固定路径为 /tmp/ike-pki-import/bundle，目录属主 root 且权限 0700，文件属主 root 且权限 0600。不要在该目录留下 password 文件。
4. 进入 HTTPS LuCI 的 VPN → IPsec VPN 管理 → IKEv2 管理 → 离线迁移或恢复。核对预览、指纹、证书和完整吊销记录再导入。系统无法判断一份外部 CRL 是否为最新。缺失 CA 或服务器私钥时不得继续。导入结束后安全移除临时文件。
5. 在初始化向导填写网络并启用 IKEv2，保留原域名和服务器身份。没有客户端私钥的旧证书可继续用于认证，但不可重新导出。PSK 与旧账号不在 NSS 中，需要单独配置。实测旧设备、新设备及已吊销设备后，再决定正式切换。失败时隔离目标端，回退到导入前的干净快照。

## English

This is a one-time conversion. Work on an isolated copy. Never commit live databases, identities, passwords, archives or generated files.

1. Freeze issuance and revocation on the old system. Take a consistent NSS SQL copy and the latest signed full CRL. Independently record the CA SHA-256 fingerprint, server hostname, device names, serial numbers and revoked entries. Do not run two writers for the same CA.
2. Use a trusted offline host with Python 3.11+, cryptography 46, certutil and pk12util. The default CA nickname is IKEv2 VPN CA. The server nickname must match its hostname. Client nicknames must match their common names. Review unrelated entries before proceeding. Supply a private PIN file with --pin-file if required. Repeat --public-only for clients without exportable private keys.
3. Convert using the example below. The output contains unencrypted private keys. Transfer it securely to an uninitialized router as /tmp/ike-pki-import/bundle. The directory must be root-owned with mode 0700 and the file root-owned with mode 0600. Do not leave a password file in that directory.
4. Open HTTPS LuCI → VPN → IPsec VPN 管理 → IKEv2 管理 → 离线迁移或恢复. Compare the preview, fingerprint, certificates and revocations before importing. A target cannot establish whether an externally supplied CRL is the latest. Missing CA or server private keys prevent migration. Remove temporary material securely after import.
5. Enable IKEv2 using the setup wizard while preserving the original server name. Original clients can authenticate without exporting their keys. Certificates without keys cannot be re-exported. PSKs and accounts outside NSS require separate setup. Test existing, new and revoked devices before cutover. Isolate the target and revert its clean snapshot on failure.

```sh
umask 077
python3 tools/nss_bundle.py /secure/nss-copy vpn.example.com /secure/current.crl /secure/bundle
```
