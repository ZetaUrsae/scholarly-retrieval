# 学术数据检索结果导出工具

> Extensible tooling for scholarly data retrieval. Supports chunked downloads, resumable manifests, record validation, and safe retries across configured sources. Respects source access policies; no credentials stored.

本仓库提供一套可扩展的检索结果获取与导出框架。当前实现面向一个学术检索平台的结果页，按记录范围分批下载 Plain Text 文件，校验通过后写入清单，并支持中断后继续补齐。架构预留来源适配层，后续可接入其他学术数据源。

> 仅用于你有权访问的数据，尊重来源访问规则。不会保存账号密码，不会绕过登录、验证码或访问限制。

## 快速开始

### 安装

```powershell
python -m pip install -e ".[test]"
python -m playwright install chromium
```

### 运行

1. 在 `config/export.local.json` 写入真实结果页 URL。该文件已 gitignore；仓库中的 `config/export.json` 只是模板。
2. VS Code 打开 `scripts/run_export.py`，按 F5，选择 `Run export configuration`。
3. 或在命令行使用 `pyproject.toml` 中 `[project.scripts]` 注册的命令：

```powershell
<command> --url "https://example.org/search/results/..." --record-content full-record
```

`--dry-run` 只读取结果总数并打印计划，不执行下载。

## 最少需要知道的配置

- `url`：当前来源的结果页链接；真实值放在本地覆盖文件中。
- `output_dir`：导出结果存放目录。
- `headless`：是否无头运行；无头模式无法人工登录或处理弹层。

完整配置项与内部机制见 [工程文档](docs/ENGINEERING.md)。

## 文档

- [工程文档](docs/ENGINEERING.md)：项目结构、完整配置、校验与重试、选择器维护、开发检查。

## 开发检查

```powershell
python -m pip install -e ".[test]"
python -m ruff check .
python -m pytest -q
```

推送到 GitHub 后，CI 会在每次 push / pull request 时执行上述两项检查。
