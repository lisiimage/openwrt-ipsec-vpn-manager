# IPsec VPN Manager 项目约定

## 版本范围

v4.0 是新应用的起点。今后的开发、测试、验收和文档均不要求兼容 v3.x 到 v4.0 的升级。不开发旧版迁移路径，不将旧版数据导入、降级或升级测试列为发布条件，不编写旧版升级指南。保留 v4 自身的备份恢复、固件更新后配置保留、卸载重装和后续版本维护。

## 发布约定

每个 ABI 发布一个压缩包。当前版本只提供四个架构包、`install.sh` 和 `SHA256SUMS`。按[构建指南](docs/v4-packaging.md)生成资产，在两个发行版上交叉验证并更新[测试记录](docs/v4-release-test-results.md)。

当前 iStoreOS 投稿状态见 [iStoreOS 投稿进度](docs/istore-submission-progress.md)。
