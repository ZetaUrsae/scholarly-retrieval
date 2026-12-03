# Scholarly Data Observatory

> A source-agnostic workspace for scholarly data collection, normalization, and analysis.
> 统一的学术文献数据观测工程：把采集、标准化、分析放在同一条可追溯链路上。

本项目提供一条可扩展的学术文献数据工作流：从检索结果页或官方 API 获取数据，转换成统一记录格式，再交给下游分析。当前内置 Web of Science 的两种采集路径，分析端提供学者潜力 V1/V2 工作流。架构对来源保持中立——新增数据库只需实现适配器，分析端无需改动。

## 核心特性

| 特性 | 说明 |
|---|---|
| 来源适配 | 统一 `CanonicalRecord` 与 `BaseAdapter` 接口，新增来源不改动分析端 |
| 可靠采集 | 结果页分批导出、逐批校验、失败重试、断点续传 |
| 可复现分析 | 记录数校验参数化，默认保持原论文结果可复现 |
| 工具链衔接 | API 数据可导出为 VOSviewer 可直接读取的关键词共现文件 |

## 能做什么

| 能力 | 入口 | 输出 |
|---|---|---|
| 结果页批量导出 | `scripts/run_export.py` | WoS tagged txt |
| Starter API 批量检索 / 单篇 / 词云 | `scripts/run_batch_download.py` 等 | CSV / PNG |
| 学者潜力 V1/V2 分析 | `scripts/run_analysis.py` | CSV + Markdown 报告 |
| 统一中间表 | `run_pipeline.py ingest` | canonical CSV |
| VOSviewer 关键词共现 | `run_pipeline.py vosviewer` | VOSviewer 可读 txt |

## 快速开始

```bash
pip install -e ".[test]"
playwright install chromium      # 首次使用导出器时执行
```

复制配置模板并填入本地凭据（两个 `*.local.*` 文件均已 gitignore，不会入库）：

- `configs/export.local.json`：结果页链接
- `configs/wosapi.local.ini`：API key 与输出路径

日常命令：

```bash
python scripts/run_pipeline.py sources                    # 查看已注册来源
python scripts/run_analysis.py                            # 学者潜力 V1/V2
python scripts/run_pipeline.py vosviewer                  # 导出 VOSviewer 关键词文件
```

## 工作流

**采集（结果页）。** `run_export.py` 按记录区间分批下载，逐批核对数量，失败时缩小范围重试，中断后从清单续传。需在有访问权限的浏览器会话中运行。输出为带标签的 WoS 全记录文本。

**检索（API）。** `run_batch_download.py` 按检索式分页拉取，写为 CSV（UID、标题、作者、期刊、年份、被引、文献类型、作者关键词）。`run_get_document.py` 按 UID 取单篇，`run_wordcloud.py` 读本地 CSV 生成词云。实测作者关键词覆盖率 99.5%。

**分析。** `run_analysis.py` 运行 V1/V2 学者潜力链。`configs/analysis.ini` 中 `expected_baseline` / `expected_evaluation` 默认为 3409 / 9267，与原论文数据一致；换批次时才修改。

**VOSviewer 导出。** VOSviewer 的 WoS 入口不读本项目的 API CSV。`vosviewer` 子命令把 CSV 转成带 `DE`（作者关键词）字段的 tagged text：

```bash
python scripts/run_pipeline.py vosviewer \
  --input data/raw/api/Remote_Sensing.csv \
  --output data/interim/vosviewer_keywords.txt
```

在 VOSviewer 中选 *Create a map based on bibliographic data* → *Read data from bibliographic database files* → *Web of Science*，分析类型选 *Co-occurrence*、字段选 *Author keywords*。关键词共现不需要参考文献字段，转换只输出实际可用字段，不补占位值。

## 项目结构

```text
configs/     配置模板与本地凭据（*.local.* 不入库）
data/        raw / interim / processed 三层，全部 gitignore
src/
  scholarly_data_observatory/   统一 schema、适配器注册、CLI
  wos_export/                   结果页导出（来源特定）
  wosapi/                       Starter API（来源特定）
  wos_txt_analysis/             学者潜力分析（分析端）
scripts/     各来源入口 + run_pipeline.py
tests/       export / api / analysis 三组
docs/        工程、研究设计、输出说明、数据血缘
```

## 接入新来源

继承 `BaseAdapter`，实现 `load()` 返回 `CanonicalRecord` 列表并注册即可。分析端通过 `as_analysis_row()` 读取其已支持的字段别名，无需改动。详见 `src/scholarly_data_observatory/adapters/base.py` 与 `docs/DATA_LINEAGE.md`。

## 开发与测试

```bash
python -m pytest -q
python -m ruff check .
```

CI 在 Python 3.11 下运行 lint 与 test。当前 21 项测试通过。

## 数据边界与限制

- 只处理有权访问的数据，遵守来源访问规则；凭据仅存本地配置，不入库。
- API CSV 不含作者机构，V1/V2 的机构相关特征会退化，不建议直接用于学者潜力分析。
- API 结果没有 `DE/ID` 原始标签，作者关键词由 `AuthorKeywords` 映射，关键词集合可能与 tagged txt 不完全一致。
- 结果页导出依赖页面选择器；来源页面改版时需更新 `configs/selectors.example.json`。

## 文档

- `docs/ENGINEERING.md`：工程配置与开发说明
- `docs/DATA_LINEAGE.md`：数据来源、流转、适配层与验证记录
- `docs/RESEARCH_DESIGN.md` / `docs/OUTPUT_REFERENCE.md`：研究设计与输出字典
