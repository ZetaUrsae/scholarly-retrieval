# 学术数据检索结果导出工具

> Extensible tooling for scholarly data retrieval. Supports chunked downloads, resumable manifests, record validation, and safe retries across configured sources. Respects source access policies; no credentials stored.

本仓库提供一套可扩展的检索结果获取与导出框架。**当前实现**面向 Web of Science 结果页，按记录范围分批下载 Plain Text 文件，并支持 `Record Content`（如 `full-record`、`full-record-and-cited-references`）。架构预留来源适配层，后续可接入 OpenAlex 等学术数据源。

> 本工具仅用于你有权访问的数据，尊重各来源的访问规则。不会保存账号密码，不会绕过登录、验证码或访问限制。

## 当前范围与扩展

- 已实现：Web of Science 结果页的分块导出、清单续传、记录数校验、失败熔断与二分重试。
- 规划中：OpenAlex 等学术数据源。新增来源时增加对应适配器，沿用现有的分块、清单、校验与重试框架。
- 当前 CLI 命令名仍为 `wos-export`，Python 包名为 `wos_export`；仓库名与具体来源解耦。

## 项目结构

```text
scholarly-retrieval/
├─ config/
│  ├─ export.json                  # 运行配置（F5 入口读取）
│  ├─ export.local.json            # 本机私有覆盖（已 gitignore，不入库）
│  └─ selectors.example.json       # 页面选择器覆盖示例
├─ downloads/                      # 导出结果（已 gitignore）
├─ scripts/
│  └─ run_export.py                # VS Code F5 入口
├─ src/wos_export/
│  ├─ cli.py                       # 命令行入口（wos-export）
│  ├─ errors.py                    # 异常分级
│  ├─ identity.py                  # 查询指纹计算
│  ├─ logging_setup.py             # 日志配置
│  ├─ models.py                    # 分块与 manifest 数据模型
│  ├─ orchestration.py             # 批处理编排、续传与重试策略
│  ├─ page.py                      # Playwright 页面交互与校验
│  ├─ planning.py                  # 分块规划与二分拆分
│  └─ exporter.py                  # 兼容旧导入的入口
├─ tests/
│  ├─ test_planning.py             # 分块、校验与默认策略测试
│  └─ test_orchestration.py        # 重试、熔断、续传与清单测试
└─ .github/workflows/ci.yml        # ruff + pytest 检查
```

## 安装

```powershell
python -m pip install -e ".[test]"
python -m playwright install chromium
```

## 运行方式

### 在 VS Code 按 F5（推荐）

1. 编辑 `config/export.json`；本机真实链接写在 `config/export.local.json`。
2. 打开 `scripts/run_export.py`。
3. 按 F5，选择 `Run WOS export configuration`。

程序会：

- 读取链接并打开结果页。
- 自动识别当前结果总数（数据变化也可适配）。
- 规划并执行分块导出。
- 校验已完成文件并跳过，继续补齐缺失范围。

### 命令行

```powershell
wos-export --url "https://example.org/search/results/..." --record-content full-record
```

`--dry-run` 会打开结果页并读取总数，只打印计划，不执行下载。常用参数还包括 `--start`、`--chunk-size`、`--output-dir`、`--profile-dir`、`--headless`、`--max-consecutive-failures`、`--log-file`。

## 配置说明（config/export.json）

- `url`：当前来源的结果页链接。仓库中的值是占位符；本机使用时把真实链接写入 `config/export.local.json`（已 gitignore），F5 入口会自动合并覆盖。命令行用 `--url` 直接指定。
- `file_format`：当前仅支持 `plain-text`。
- `record_content`：当前来源支持 `author-title-source`、`author-title-source-abstract`、`full-record`、`full-record-and-cited-references`、`custom-selection`。
- `output_dir`：导出目录。
- `profile_dir`：浏览器会话目录；`null` 表示每次使用全新临时会话。
- `headless`：是否无头运行；无头模式无法人工登录或关闭 Cookie 弹层。
- `delay_seconds`：每个成功批次后的固定等待秒数。
- `download_timeout_seconds`：等待来源生成下载文件的超时秒数。
- `chunk_size`：可选覆盖项（`100`/`500`/`1000`）。不设置时当前来源的 `full-record-and-cited-references` 取 `500`，其余取 `1000`。
- `fallback_min_chunk_size`：失败后二分重试的最小范围，默认 `1`。
- `max_consecutive_failures`：连续失败多少个分块后停止，默认 `3`，用于避免无效重试。
- `fail_on_unresolved`：仍有未解决范围时是否以错误退出。
- `log_file`：可选日志文件路径；`null` 表示只输出到控制台。
- `selectors`：可选自定义选择器文件路径。

说明：`start`、`end` 不需要在配置中展示。程序默认从第 1 条开始，并实时读取当前总数。

## 导出与校验机制

- 当前来源按 `PT` 标签计数，并与目标分块大小比对；新增来源需实现自己的校验规则。
- 校验通过后才写入 `manifest.json`，清单使用临时文件原子替换，避免写坏。
- 清单记录查询指纹、`record_content` 与文件格式；换查询或换导出内容后会拒绝复用旧结果，防止数据混用。
- 重跑时先校验清单中的文件；文件缺失或条数不符会移除对应清单记录并重新导出。

## 失败重试机制

- 下载超时：先在原范围重试一次；仍失败才进入二分拆分。
- 只有记录数不符等分块级错误才做二分（例如 `500 -> 250 -> 125 ...`）。
- 页面交互错误与浏览器崩溃不会拆分，直接终止，避免把定位器失效当作范围过大。
- 连续失败达到 `max_consecutive_failures` 时整体停止。
- 拆分过程写 `fallback-log.jsonl`；达到最小范围仍失败写 `unresolved-log.jsonl`，并继续处理其他范围。
- 所有运行日志带时间戳，可通过 `log_file` 落盘。

## 页面选择器更新

若当前来源的页面改版导致按钮定位失败：

1. 复制 `config/selectors.example.json` 为新文件。
2. 修改选择器（包括 `record_content_option` 和 `custom_content_option`）。
3. 在配置中把 `selectors` 指向新文件。

## 开发检查

```powershell
python -m pip install -e ".[test]"
python -m ruff check .
python -m pytest -q
```

推送到 GitHub 后，CI 会在每次 push / pull request 时执行上述两项检查。
