# 数据来源与流转 / Data lineage

## 来源关系（整理前）

三个项目原本是两条采集路线加一个分析端：

| 项目 | 角色 | 输出 | 与分析端关系 |
|---|---|---|---|
| WosExport | WoS 结果页分批导出 | tagged plain text (`FN/VR/PT/.../ER`) | 格式兼容，但批次不同 |
| WoSAPI | WoS Starter API | CSV（`UID,Title,...,AuthorKeywords`） | 原分析端不读 CSV |
| WoSTxtAnalysis | 学者潜力分析 V1/V2 | CSV 与 Markdown 报告 | 只读 tagged txt |

批次差异：fresh 导出末文件为 `wos_014001-014919.txt`，约 14,919 条；分析端硬编码期望 baseline 3,409 + evaluation 9,267 = 12,676 条。两者不是同一批数据，因此原状态下无法直接串接。

## 统一后的流转

```text
来源 A: WoS 结果页 txt  ─┐
来源 B: WoS API CSV     ─┼─> BaseAdapter -> CanonicalRecord -> data/interim/*.csv
来源 C: 未来数据库      ─┘                                      │
                                                               v
                                              分析端（V1/V2）-> data/processed + reports
```

- `CanonicalRecord` 定义在 `src/scholarly_data_observatory/schema.py`，字段为来源无关的文献元数据。
- `as_analysis_row()` 把规范记录映射成分析端已支持的列别名（`UT/TI/AU/AF/C1/RP/PY/SO/DE/TC/DT`）。
- 中间表额外保留 `Source Database` 与 `Source File` 两列，用于溯源。

## 新增来源的步骤

1. 在 `src/scholarly_data_observatory/adapters/` 新建模块，继承 `BaseAdapter`，实现 `load(paths)`，返回带 `source_database` 与 `source_file` 的 `CanonicalRecord`。
2. 模块末尾调用 `register_adapter(YourAdapter)`，并在 `adapters/__init__.py` 导入该模块。
3. 用一份真实样本记录写映射测试，确认作者、机构、年份、关键词、被引、文献类型不丢失。
4. 运行 `python scripts/run_pipeline.py sources` 确认新来源已注册。

不需要改动 `wos_txt_analysis` 的任何模块。

## VOSviewer 导出分支

`src/scholarly_data_observatory/vosviewer.py` 提供 CSV → WoS tagged txt 的转换，供 VOSviewer 的 "Web of Science" 读取入口使用。字段映射：`UID→UT`、`Title→TI`、`Authors→AU`、`Journal→SO`、`Year→PY`、`Citations→TC`、`DocumentType→DT`、`AuthorKeywords→DE`、`KeywordsPlus→ID`、`WoSCategory→WC`。

当前样本（`Remote_Sensing.csv`）实测：9,884 条记录全部转换，9,833 条含作者关键词，覆盖率 99.5%，去重关键词 16,500 个。作者关键词写入 `DE`，对应 VOSviewer 的 "Author keywords" 共现分析。缺失字段跳过而不是填空，避免伪数据进入图谱。

注意：WoS 网页导出一次上限 500 条；API 路径不受此限制，这是使用 API 的主要收益。但 VOSviewer 的关键词共现只依赖关键词字段，不依赖参考文献，因此不需要 API 提供引用数据。

## 验证记录（2026-12-03）

- 分析链在新项目中重跑：baseline 3409 / evaluation 9267，与原项目一致。
- 8 个分析输出中 7 个 SHA-256 与原文件完全一致。`stratified_analysis_v2.csv` 仅在相关系数末尾 1 位浮点精度上有差异（约 1e-16），源于 pandas 版本差异，不属于数据或逻辑变化。
- 原项目中 `test_select_and_label_pipeline_core` 一项在 pandas 3.x 下因 `collaborator_orgs` 列缺失而失败；该失败在原目录同样存在，非迁移引入。
- ruff 检查通过（原项目的历史格式问题通过 per-file-ignores 保留）。
- 敏感文件 `configs/export.local.json` 与 `configs/wosapi.local.ini` 都已 gitignore，secret 扫描确认不在可提交文件中。

## 已知限制

- API CSV 缺少 `DE/ID` 原始标签，其 `AuthorKeywords` 会映射到 `DE`；关键词集合可能与 tagged txt 不完全一致。
- API 结果没有作者机构字段，分析端的机构相关特征会退化为 `unknown_org`，因此当前 API 来源仅用于检索与词云，不建议直接用于 V1/V2 学者潜力分析。
- WoS 结果页导出仍依赖页面选择器，来源页面改版时需更新 `configs/selectors.example.json`。
