# Scholarly Data Observatory

统一的学术文献数据观测工程：把多个来源的采集、标准化和分析放在同一条可追溯的链路上。

当前内置两个来源：WoS 结果页批量导出（`wos_export`）、WoS Starter API（`wosapi`）。分析端沿用原 WoSTxtAnalysis 的 V1/V2 学者潜力工作流。新数据库通过适配器接入，不改动分析端。

## 目录结构

```text
ScholarlyData_Observatory/
├─ configs/
│  ├─ export.example.json      # 导出配置模板（可入库）
│  ├─ export.local.json        # 本机真实检索链接（gitignore，不入库）
│  ├─ selectors.example.json   # 页面选择器覆盖示例
│  ├─ wosapi.example.ini       # API 配置模板
│  ├─ wosapi.local.ini         # 本机 API key（gitignore，不入库）
│  └─ analysis.ini             # 分析配置（含记录数校验参数）
├─ data/
│  ├─ raw/                     # 原始来源数据（gitignore）
│  │  ├─ export/               # WoS 结果页导出的 tagged txt
│  │  ├─ api/                  # WoS API 导出的 CSV
│  │  ├─ baseline_2015_2017/
│  │  └─ evaluation_2020_2023/
│  ├─ interim/                 # 统一中间表（gitignore）
│  └─ processed/               # 分析结果（gitignore）
├─ src/
│  ├─ scholarly_data_observatory/   # 统一 schema、适配器注册、CLI
│  ├─ wos_export/              # 原 WosExport 包（来源特定）
│  ├─ wosapi/                  # 原 WoSAPI 包（来源特定）
│  └─ wos_txt_analysis/        # 原 WoSTxtAnalysis 包（分析端）
├─ scripts/                    # 三个来源脚本 + run_pipeline.py
├─ tests/                      # export / api / analysis 三组
└─ docs/
```

## 快速开始

1. 安装依赖（Python 3.11+）：

```bash
pip install -e ".[test]"
playwright install chromium    # 首次运行导出器需要
```

Playwright 固定为 1.63.0，与本机已缓存的 Chromium 版本匹配。若更新版本，需要同步重跑 `playwright install chromium`。

2. 配置本地凭据（均不入库）：

- `configs/export.local.json`：只填真实 `url`，覆盖模板占位值。
- `configs/wosapi.local.ini`：填入 `key` 及输出路径。

3. 常用命令：

```bash
python scripts/run_export.py                       # WoS 结果页分批导出
python scripts/run_batch_download.py               # WoS API 批量检索
python scripts/run_analysis.py                     # 原 V1/V2 分析链
python scripts/run_pipeline.py sources             # 列出已注册来源
python scripts/run_pipeline.py ingest --source wos_txt --input data/raw/export
python scripts/run_pipeline.py analyze             # 统一入口运行分析
python scripts/run_pipeline.py vosviewer           # API CSV -> VOSviewer 可读的 WoS txt
```

### 导出给 VOSviewer 做关键词共现

VOSviewer 的 WoS 入口读 tagged plain text，不认本项目的 API CSV。`vosviewer` 子命令把 CSV 转成带 `DE`（作者关键词）字段的 WoS 格式：

```bash
python scripts/run_pipeline.py vosviewer \
  --input data/raw/api/Remote_Sensing.csv \
  --output data/interim/vosviewer_keywords.txt
```

命令会打印记录总数、带关键词的记录数和覆盖率，便于导入前核对。在 VOSviewer 中选 `Create a map based on bibliographic data` → `Read data from bibliographic database files` → `Web of Science`，分析类型选 `Co-occurrence`、字段选 `Author keywords`。关键词共现不需要参考文献字段，因此转换只输出可用字段，不补占位值。

## 分析链的可复现性

`configs/analysis.ini` 中的 `expected_baseline` / `expected_evaluation` 默认为 `3409` / `9267`，与原论文数据一致。默认值保证原始结果可复现；换用新批次数据时才修改这两个值。

## 接入新数据库

实现一个 `BaseAdapter` 子类，在 `load()` 中返回 `CanonicalRecord` 列表并注册即可。分析端通过 `as_analysis_row()` 读取其已支持的字段别名，无需改动。详见 `src/scholarly_data_observatory/adapters/base.py` 与 `docs/DATA_LINEAGE.md`。

## 边界说明

- 本项目只处理你有权访问的数据，遵守来源访问规则。
- `configs/export.local.json`、`configs/wosapi.local.ini` 含敏感信息，已 gitignore，禁止提交。
- 原始导出数据与分析结果均为本地文件，不入库。
