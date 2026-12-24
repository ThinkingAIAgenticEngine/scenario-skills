# Migration Output Templates

## Mandatory Execution Report

The execute-mode deliverable is **`数开资产改读执行报告.md`**. Save it in the user's requested output directory, or by default under `cases/<项目标识>-<执行日期时间>/` in the current working directory alongside this run's configurations, results, and evidence. Use a separate directory per execution to avoid overwriting other projects or historical runs. On resumption, update the same report while retaining completed facts and unresolved items.

**[MANDATORY REPORT LANGUAGE]** Write the complete report in Simplified Chinese regardless of the language of these instructions or the chat. This includes the filename, document title, numbered/unnumbered section headings, all table headers, status labels, link descriptions, and explanatory prose. The English headings/tables later in this reference describe the schema; never copy their English presentation labels into the report. Use the Chinese presentation template below. Preserve actual asset names and technical identifiers/SQL/URLs/raw diagnostics rather than renaming assets or changing technical values. Explain raw English diagnostics in Chinese.

### Required Chinese Presentation Template

```markdown
# 数开资产改读执行报告

## 1. 执行结论

执行状态：完成／部分完成／失败／阻塞／待确认。

## 2. 原新资产对照

| 资产类型 | 原资产 ID | 原资产名称 | 原资产链接 | 改读后资产 ID | 改读后资产名称 | 改读后资产链接 | 实现模型／类型 | 状态 | 待核对项 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## 3. 数据接入与配置检查

## 4. 口径与时间说明

## 5. 数据验证

业务适用性与最终验收待人工确认。

## 6. 问题与后续动作

## 7. 验证边界与证据
```

Populate every section with actual evidence; do not deliver an empty template. For any extra table, translate all presentation headers into Chinese too. Use Chinese statuses such as `待确认`, `准备完成未执行`, `跨源校验中`, `跨源校验失败`, `创建失败`, `创建后读回失败`, `创建并读回成功待数据验证`, `数据验证通过`, `暂不支持`, and `已存在且复用`. Use `未创建` for an absent new ID and `未获取` for an unavailable link. Historical-baseline labels must also be Chinese, for example `基于历史配置` and `待确认：是否使用历史配置`.

Report structure:

1. **Execution conclusion**: complete, partially complete, failed, blocked, or awaiting confirmation. Include execution time, host, project, workspace, and authorization scope.
2. **Original-to-migrated assets**: use the table below for every input asset, including failed, skipped, and pending entries. Record names, IDs, and official links for both originals and replacements.
3. **Data access and configuration checks**: record prerequisites and actual changes for connecting already processed DataOps data: source tables/fields, required coverage, target-project read authorization, Model Mapping and validation, and visibility for the relevant SQL usage. Mark each as reused, added, modified, not executed, or blocked, and link configuration files/evidence. Normal execution uses modeled tables; do not default to creating test tables, producing test data, developing/running tasks, or creating original test assets. Describe test preparation separately only when explicitly requested.
4. **Definitions and time semantics**: record key mappings, grain/aggregation changes, windows, inclusion of today, cutoff, original/target effective time zones, and parameter handling.
5. **Data validation**: record definition readback, completed computation, and executed reconciliation. If not authorized or not executed, explicitly mark it as not executed and pending data validation. Creation success is not data agreement.
6. **Issues and next actions**: describe resolved issues, reasons for failures/skips, and specific open questions or user actions.
7. **Validation scope and evidence**: state which model/SQL paths and snapshot/periodic-refresh scenarios were or were not verified. Link configuration, readback, query, and difference files. Do not include full member records, tokens, or secrets in the report.

Include only actual execution or supported evidence. Explain inapplicable items. Never fabricate asset IDs, links, validations, or reconciliation results. Save a local report while authorization is pending; generating a report does not justify bypassing an execution gate.

Read the saved report back and verify IDs, numbers, and status against evidence. Check that local links resolve relative to the report. Inspect all headings, tables, statuses, and prose for the Chinese presentation requirement, allowing unchanged actual asset names and technical evidence only. Return a short conclusion, outstanding items affecting continuation, and `[数开资产改读执行报告](absolute-report-path)` in chat; do not repeat the full asset list.

## Scope and Today's-Data Checklist

| Asset type | Original ID | Original name | Migration recommendation evidence | Processed table | Includes today (yes/no/unknown) | Time interpretation and time zone | Today's production confirmation and cutoff | Planned path | Status/blocker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

When today is included, explicitly identify affected assets and tables. Ask the user whether today's data is produced, its refresh frequency, and cutoff. Do not execute pending items or automatically narrow the date range.

## Model Mapping Configuration Record

Record template path/compatibility, generated workbook, Datasource/database table, route_code, asset mappings, added/replaced/reused status, import results, configuration IDs, and per-item validation. Preserve failure diagnostics rather than reporting the outer ok field alone.

Attach production-table authorization evidence: owning workspace, resource group, exact tables or full-database scope, target project, change/reuse decision, and ACTIVE readback. Record the original time zone, project default, template value, creation-parameter handling, and actual post-creation/query values separately. A single 99 does not prove every stage was verified.

## Original-to-Migrated Asset Comparison

| Asset type | Original ID | Original name | Original link | Migrated ID | Migrated name | Migrated link | Model/type | Status | Open checks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

Include all originals. Use statuses such as awaiting confirmation, prepared but not executed, Model Mapping validation running/failed, creation failed, post-creation readback failed, created/read back but pending data validation, data validation passed, unsupported, or existing/reused. For an uncreated asset, write not created. Do not substitute the original ID, a placeholder number, or a guessed link.

Also record the original configuration source (latest current or user-approved history), actual version/time or their absence, current-read errors, consent scope, and selected historical version. Without consent after a failed current read, use awaiting confirmation for historical configuration or skipped because historical fallback was not authorized; the new asset ID remains not created. Explicitly label historical migrations as based on historical configuration. Do not present them as migrations of, or verified agreement with, the latest current configuration.

Obtain original and migrated links separately through `analysis-meta asset url-get`: use `--resource-type report` for reports, `cluster` for clusters, and `tag` for tags, plus real resource IDs and the target project/host. Samples returned official URLs for all three types; use actual responses in each environment. If no URL is returned, state not obtained and retain name/ID without guessing a link. Include key definition differences and execution scope. Distinguish creation from verified data agreement. A request for a list does not authorize broad queries.

For a completed test, also include the actual window/cutoff, daily/aggregate differences, cluster membership differences in both directions, tag membership/value differences, export completeness, computation status, and evidence paths. State which model/SQL and snapshot/periodic-refresh paths were tested; do not generalize a simple sample to all paths.

Data validation covers configuration readback, computation state, data completeness, and reconciliation only. It does not replace human business validation. Without a human decision, state that business suitability and final acceptance await human confirmation, even when all data differences are zero.

For assets including today, report today's result, latest production/refresh method, verifiable cutoff, and unknowns separately. Distinguish snapshot agreement from confirmed continuous-refresh capability. One agreeing query does not establish continuity. If no related DataOps task exists, describe read-only investigation scope, existing table usability, affected assets, blockers, and recommendations; explicitly state that no table or development task was added or executed.
