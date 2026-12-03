---
name: ae-physical-property-governance
description: "Use this skill to audit physical event-property reporting in an AE project when the user asks which physical properties lack recent data, have stopped reporting, or have no matching physical column. Accept a project ID and produce a classified CSV with observed partition dates. Optionally flag physical user properties marked unavailable in real time."
---

# Physical Property Governance Skill v1.0.1

## Use This Skill When

- The user asks which physical event properties in an AE project are missing recent reporting or have no matching physical column.
- Audit `event_prop` event properties by default. Add `--include-user-props` when the user requests a metadata check of `user_prop` availability.
- Keep the audit read-only. Use any findings as evidence for manual review of tracking or dependencies.

## Programmatic Guards

The scripts enforce these checks during the audit.

| Guard | Script | Trigger Point | Behavior |
|-------|--------|---------------|----------|
| CLI login + project access + event table discovery | `scripts/check_prerequisites.py` | Step 0 | Failure → exit 1 (FATAL) |
| Directory completeness and classification evidence | `scripts/run_governance.py` | Steps 1–3 | Record missing evidence and failed or skipped checks in summary `issues` |
| CSV rows and summary | `scripts/validate_result.py` | After Step 4 | Invalid structure, status, or row count → exit 1 |

## Style Conventions

1. **Output headers are Chinese by default**, fixed 12 columns (see Output Contract).
2. Use the Chinese `select_type` mapping for the property data type column.
3. **When the property Chinese name (`prop_desc`) is empty, display "—"**.
4. **"最后上报时间" (last report date)** is the latest observed partition date with a non-null value. Use `—` for findings without that evidence.
5. **Conclusion first**: present the classification result table before methodology evidence.
6. Use `ae-cli`. If a command fails, check its parameters, date format, and permissions.
7. The default final CSV goes to `{workspace}/output/`.
8. Run all AE queries sequentially. Wait for each candidate's `MAX("$part_date")` query to finish before starting the next one.

## Top-Level Flow

| # | Step | Output | Verification Gate |
|---|------|--------|-------------------|
| 0 | Prerequisites check | SUCCESS/FATAL | `scripts/check_prerequisites.py --project-id <pid>` |
| 1 | Coarse screen of candidate physical properties | Candidate set | Complete property export and recent-window counts |
| 2 | Identify carrying events and physical columns | Binding and column evidence | Verified report events and exact column names |
| 3 | Look back and classify | Findings and unresolved checks | Verified partition dates and coverage |
| 4 | Emit governance CSV and summary | CSV and `<csv>.summary.json` | `scripts/validate_result.py` |

## Analysis Framework (Four Governance Dimensions)

### 1. Recency diagnosis
Count non-null values per physical column over the recent `$part_date` window, 10 calendar dates by default. Zero shows that the query found no non-null values within the scanned window.

### 2. Materialization diagnosis
Read the complete accessible property directory from `analysis-meta property export`. Verify the property type and map `prop_name` to an exact column returned by `analysis sql-table columns`. If the column is absent, report `未发现物理列` for the selected view and verify the mapping before recommending a definition change.

### 3. Event binding diagnosis
Use `analysis-meta property related-events` and verify the event types before selecting entries with `source_type='report'`. A confirmed empty set of report events supports `未绑定事件` for the current metadata. Record missing event type or binding evidence in the summary.

### 4. Reporting history traceback
Use `MAX("$part_date")` on the selected event table with a non-null property filter over up to 730 days within the observed range. Use related-event names for binding evidence. A successful query with no matching date supports `可查范围内无上报`. Record query failures as unresolved in the summary.

Priority: dimension 3 (binding) → dimension 2 (materialization) → dimension 4 (traceback) → dimension 1 (recency).

## Boundary Statement

Limit event binding and reporting-history checks to physical event properties. Use the optional user-property path for a metadata-only check, where `UN_REAL_AVAILABLE` supports `实时不可用`. Use this workflow for reporting health within the observed table range. Virtual, dimension-table, and exchange-rate properties and business-value distribution checks require their own workflows.

## Degradation Strategy

- **Short or empty data range**: report the observed dates and any missing coverage. An empty traceback result applies only to its checked dates.
- **More than 300 physical columns**: the default run skips the full-column scan and records limited coverage. Use `--chunk-scan` for sequential batches of 200 columns or `--force-window-scan` for a single scan.
- **Event table unresolved**: stop discovery when there is no authorized `eventView`. With multiple candidates, confirm the target from the discovered references and pass its exact `sql_reference` with `--event-table`.
- **Missing evidence or a skipped or failed check**: report the issues and any verified findings as `PARTIAL`. If all candidate checks fail and there are no findings, return `ERROR`. Use `EMPTY` when the requested scope was fully checked and yielded zero findings.

## Verification

- Check each classification against the corresponding evidence below and review all issues before interpreting totals.
- Sample one property per reported category and verify the CSV against the metadata and partition range used by the audit.
- Before considering deletion, use `ae-cli analysis-meta property influence-list` with the project's ID, property name, and table type. Review every returned dependency first.

## Global Conventions

- `SUCCESS` contains findings for a completed check. `EMPTY` means the requested scope was checked with zero findings. Deliver `PARTIAL` with its recorded limitations. Stop on `ERROR` or `FATAL` and resolve the reported issue before delivery.
- The default final CSV goes to `{workspace}/output/` in UTF-8 with BOM. The summary is saved next to it.
- `--window-days` accepts 1–30 calendar dates, including the query's current date. The default is 10.

## Detailed Steps

### Step 0: Prerequisites Check

**Executor**: Orchestrator (runs the script)
Follow `ae-analysis` context preparation for the current conversation. Run `ae-cli context prepare` before resolving the project, then `ae-cli context prepare --project-id "$PROJECT_ID"` for the resolved project. Complete each preparation and reuse its host and session. Set `PROJECT_ID` and `WORKSPACE` for the run.

```bash
python scripts/check_prerequisites.py --project-id "$PROJECT_ID"
```

The script checks the local CLI and project access, and discovers the authorized event table through paginated `analysis sql-table list`. Use the same `--host` and `--event-table` for both scripts when supplied. Resolve `FATAL` checks before running the audit.

### Steps 1-4: One-Shot Main Flow

**Executor**: Orchestrator (runs the script)
**Verification gate**: `python scripts/validate_result.py --csv <csv> --summary <summary.json>`

```bash
python scripts/run_governance.py \
  --project-id "$PROJECT_ID" \
  --window-days 10 \
  --output "$WORKSPACE/output/物理属性治理清单.csv"
```

Add `--include-user-props` for the optional metadata check. Validate the CSV and its matching summary after the run. When the status is `PARTIAL`, present the verified findings alongside the specific unchecked items or coverage limits.

## Output Contract

### Final Deliverable
- Format: CSV (UTF-8 with BOM, opens directly in Excel); the path is set by `--output`.
- Fixed Chinese headers (12 columns):

| 属性名 | 属性中文名 | 属性类型 | 实时可用状态 | 连接状态 | 数据状态 | 所属表 | 上报事件列表 | 最后上报时间 | 距今天数 | 分类 | 处置建议 |
|---|---|---|---|---|---|---|---|---|---|---|---|

### Column Value Rules

| Column | Value Rule |
|---|---|
| 属性名 | `prop_name` |
| 属性中文名 | `prop_desc`; display "—" when empty |
| 属性类型 | Chinese mapping of `select_type` (see the table below) |
| 实时可用状态 | `real_status`: `REAL_AVAILABLE`→可用; `UN_REAL_AVAILABLE`→不可用; `REAL_IN_USE`→使用中 |
| 连接状态 | `has_connected`: `true`→已连接; `false`→未连接 |
| 数据状态 | `data_status`: `normal`→正常; `abnormal`→异常; `disconnected`→未接通 |
| 所属表 | `table_type` → 事件 / 用户 |
| 上报事件列表 | Confirmed report events from `related-events` as `event_name,event_chinese_name`, separated by `;\n`. A verified empty set is `无`. User properties show `—`. |
| 最后上报时间 | Latest observed partition date when available, otherwise `—` |
| 距今天数 | Query reference date minus the observed partition date, otherwise `—` |
| 分类 | Evidence-based labels listed below |
| 处置建议 | Verify event bindings, property mapping, business usage, or availability as appropriate |

### Property Type Mapping (select_type → Chinese)

| select_type | 属性类型 |
|---|---|
| `number` | 数值 |
| `string` | 文本 |
| `bool` | 布尔 |
| `datetime` | 日期时间 |
| `array_string` | 列表 |
| `row` | 对象 |
| `array_row` | 对象组 |
| other unknown values | output `select_type` as-is |

### Classification Rules (mutually exclusive, evaluated top-down)

```
confirmed empty report-event bindings            → 未绑定事件
has report events but no matching physical column → 未发现物理列
successful traceback with no matching date         → 可查范围内无上报
latest observed partition date 31–180 days ago     → 半年内未上报
latest observed partition date 181–365 days ago    → 1年内未上报
latest observed partition date 366–730 days ago    → 2年内未上报
latest observed partition date up to 30 days ago   → 正常 (filtered out)
optional user-property metadata UN_REAL_AVAILABLE  → 实时不可用
```

## Self-Check

- Before the run, verify project access and the authorized event table.
- Before drawing conclusions, review the observed dates, scan coverage, and summary issues.
- Before delivery, run `validate_result.py` to verify the 12-column CSV and its summary.

## Pitfall Log

| # | Pitfall | Impact | Solution |
|---|---------|--------|----------|
| 1 | Comparing every exported property with event columns | Derived properties get flagged as missing | Confirm the physical property type before checking the column |
| 2 | A column lookup or traceback fails | Classification lacks evidence | Record the failure and verify the table, column mapping, and permissions |
| 3 | A short observed data range | Older reporting history is unavailable | State the checked range alongside the finding |
| 4 | Related event type or binding result is missing | Binding evidence is incomplete | Track the unresolved property in the summary |
| 5 | System columns are treated as business properties | The audit includes internal fields | Apply the script's system-column exclusions |
| 6 | Property type and data type are confused | The CSV displays the wrong type | Use `select_type` for the data type column |
