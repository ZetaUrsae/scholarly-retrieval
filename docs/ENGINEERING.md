# 工程文档

本文记录项目结构、完整配置、校验与重试策略，以及开发检查方式。面向使用者的入门说明见 [README](../README.md)。

## 当前范围与扩展

- 已实现：结果页的分块导出、清单续传、记录数校验、失败熔断与二分重试。
- 规划中：接入其他学术数据源。新增来源时增加对应适配器，沿用现有的分块、清单、校验与重试框架。
- CLI 命令名、Python 包名沿用历史实现，与仓库名解耦；后续可统一调整。

## 项目结构

```text
scholarly-retrieval/
├─ config/
│  ├─ export.json                  # 运行配置模板（F5 入口读取）
│  ├─ export.local.json            # 本机私有覆盖（已 gitignore，不入库）
│  └─ selectors.example.json       # 页面选择器覆盖示例
├─ downloads/                      # 导出结果（已 gitignore）
├─ scripts/
│  └─ run_export.py                # VS Code F5 入口
├─ src/<python_package>/
│  ├─ cli.py                       # 命令行入口（由 pyproject.toml 注册）
│  ├─ errors.py                    # 异常分级
│  ├─ identity.py                  # 查询指纹计算
│  ├─ logging_setup.py             # 日志配置
│  ├─ models.py                    # 分块与 manifest 数据模型
│  ├─ orchestration.py             # 批处理编排、续传与重试策略
│  ├─ page.py                      # 页面交互与校验
│  ├─ planning.py                  # 分块规划与二分拆分
│  └─ exporter.py                  # 兼容旧导入的入口
├─ tests/
│  ├─ test_planning.py             # 分块、校验与默认策略测试
│  └─ test_orchestration.py        # 重试、熔断、续传与清单测试
└─ .github/workflows/ci.yml        # ruff + pytest 检查
```

模块职责：

- `page.py`：打开结果页、处理弹层、操作导出对话框、读取总数、保存并计数下载文件。
- `orchestration.py`：按范围规划批次、校验清单、执行重试策略、输出运行日志。
- `models.py`：分块模型与 `manifest.json` 的读写、指纹校验、原子替换。
- `planning.py`：分块规划与失败范围二分。
- `errors.py`：区分页面交互错误、分块错误、下载超时和浏览器崩溃。
- `identity.py`：计算查询指纹，防止不同查询的结果混用。
- `logging_setup.py`：带时间戳的控制台与文件日志。
- `exporter.py`：兼容旧导入的薄入口。

## 完整配置项（config/export.json）

- `url`：当前来源的结果页链接。仓库中的值是占位符；本机真实链接写入 `config/export.local.json`，F5 入口会自动合并覆盖。命令行用 `--url` 直接指定。
- `file_format`：当前仅支持 `plain-text`。
- `record_content`：当前来源支持的选项，例如 `author-title-source`、`author-title-source-abstract`、`full-record`、`full-record-and-cited-references`、`custom-selection`。
- `output_dir`：导出目录。
- `profile_dir`：浏览器会话目录；`null` 表示每次使用全新临时会话。
- `headless`：是否无头运行；无头模式无法人工登录或关闭 Cookie 弹层。
- `delay_seconds`：每个成功批次后的固定等待秒数。
- `download_timeout_seconds`：等待来源生成下载文件的超时秒数。
- `chunk_size`：可选覆盖项（`100`/`500`/`1000`）。不设置时按 `record_content` 自动选择默认值。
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

## 开发检查与 CI

```powershell
python -m pip install -e ".[test]"
python -m ruff check .
python -m pytest -q
```

推送到 GitHub 后，CI 会在每次 push / pull request 时执行 `ruff check` 和 `pytest`。CI 配置位于 `.github/workflows/ci.yml`。
