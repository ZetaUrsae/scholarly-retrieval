# 学术数据检索结果导出工具

> Extensible tooling for scholarly data retrieval. Supports chunked downloads, resumable manifests, record validation, and safe retries across configured sources. Respects source access policies; no credentials stored.

它帮你把学术检索平台的结果页按批次下载下来，自动核对每批记录数；中途停下来后，可以从已完成的位置继续，不必重复下载。当前实现面向一个学术检索平台，架构上预留了来源适配层，后续可扩展到其他来源。

## 适合谁用

- 需要批量保存检索结果的研究人员和图书馆员
- 结果数量较大、单次下载不稳定的场景
- 希望中断后只补齐缺失部分，而不是从头再来的人

## 它能做什么

- 按记录范围分批下载，降低单次请求压力
- 逐批核对记录数，校验通过后才记入清单
- 失败时缩小范围重试；连续失败会停止，不会无限重试
- 记录已完成范围，重跑时自动跳过
- 不保存账号密码，不绕过登录、验证码或访问限制

## 开始使用

1. 准备 Python 3.11+ 与项目依赖，安装命令见 [工程文档](docs/ENGINEERING.md)。
2. 在 `config/export.local.json` 填入你的结果页链接；该文件不会入库。
3. 用 VS Code 打开项目，按 F5 运行；也可使用安装后生成的命令行工具。

建议首次运行先做一次空跑，确认能读取结果总数。具体参数和完整配置见工程文档。

## 限制

- 只用于你有权访问的数据，并需尊重来源的访问规则。
- 无头模式无法人工登录或处理弹层。

## 更多

- [工程文档](docs/ENGINEERING.md)：安装命令、完整配置、内部机制、开发与 CI 说明。
