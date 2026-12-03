# ae-cli Adapter

> The `--definition` field format follows `references/ai_models.md` and the selected model's reference in the `ae-analysis` skill. Command names were checked against `ae-cli 6.1.43` help. Use the product Skill for the target release to resolve differences.

---

## 0. Runtime environment facts (measured in the AE Agent sandbox)

The following were confirmed by direct measurement when running on AE Agent, and they bear directly on how commands must be written:

| Fact | Consequence for how you write commands |
|---|---|
| The analysis commands require an installed, authenticated `ae-cli` | Use the active authenticated environment and verify command availability with `--help` |
| The sandbox's `auth.host` is an **internal address**, which does not mean the environment has changed — the data and the external entry point are the same | **Do not pass `--host`**; let the CLI use the current host. Hardcoding a host introduces errors |
| Python is `/usr/bin/python3` (3.11), and **there is no `python` command** | Always invoke scripts as `python3 scripts/xxx.py` |
| The agent's cwd when running commands = **the skill package root** | Relative paths like `scripts/xxx.py` resolve directly |
| A temporary base directory can be shared by multiple runs | Put intermediate artifacts in the private run directory defined in SKILL.md |
| Event-table SQL requires a `"$part_date"` partition predicate | Use a bounded predicate on the discovered partition column |

> **When SQL contains single quotes, pass parameters through Python subprocess** — this holds in the sandbox too (verified). Shell escaping is just as error-prone there.

---

## 1. Common conventions

### Global rules

Before running any ae-cli command, obey the mandatory constraints of the `ae-analysis` skill:

- **PROJECT_ID_GATE**: validate `project_id` before any data pull (`ae-cli analysis-meta event list --project-id <id>`). Reuse the validated project context within the session.
- **QUERY_EXISTING_FIRST**: search existing reports before writing an ad-hoc query (`ae-cli analysis report list`), to avoid reinventing what already exists.

### Empty result handling

**An empty result means the query succeeded and matched no data. That is a normal result — do not retry, and do not reword the query to try again.**

But distinguish carefully:

- "Genuinely no data" → normal
- "There should be data, but it reads zero" → possibly a convention problem or a feed interruption; branch to Step 08

### Query cache

`analysis adhoc run` enables `--use-cache` by default. **When troubleshooting, add `--use-cache false`** — otherwise recently changed data keeps hitting the stale cache and you see a stale zero.

### Result set size

Subscription detail data is large. **Never return detail rows from SQL.** The state machine aggregates server-side; return aggregates only.

---

## 2. Metadata discovery (used by Step 01)

### List events

```bash
ae-cli analysis-meta event list --project-id <project_id> --queries '["<keyword>"]'
```

Search concept by concept using the keywords in `config/concept_candidates.md`.

### List event properties

```bash
ae-cli analysis-meta property list \
  --project-id <project_id> \
  --table-type event \
  --event-name "<event_name>" \
  --queries '["<keyword>"]'
```

### List user properties

```bash
ae-cli analysis-meta property list \
  --project-id <project_id> \
  --table-type user \
  --queries '["<keyword>"]'
```

> ⚠️ The same concept may exist on both sides with **different values**. A user property holds the current value; an event property holds the value at the moment the event fired.
> Prefer **event properties** for cohort and attribution analysis.

### Find candidate values for a known property

```bash
ae-cli analysis filter-value list \
  --project-id <project_id> \
  --table-type event \
  --event-name "<event_name>" \
  --property-name "<property_name>"
```

Use the returned `data.items` to check exact spellings and locate candidate enum values. This call gives permission-filtered candidates without counts or a guarantee of completeness. Use the grouped query below to establish which values occur in the confirmed scope.

### Verify observed values and frequencies

For each confirmed subscription event and its verified state, trial or product field, group the in-scope records by exact stored value. Include nulls and low-frequency values so the resulting mapping covers spelling variants and hidden states. Reuse a saved report if it matches the event, field, date range, time zone and filters. Otherwise, use read-only SQL. Resolve the table and column through `analysis sql-table list` and `analysis sql-table columns` with `--project-id <project_id>` and the same `--usage analysis`. Use the returned `sql_reference` for the table and exact column identifiers from the same project.

```sql
SELECT e."<verified state column>" AS state_value,
       COUNT(*) AS event_count,
       SUM(COUNT(*)) OVER () AS scope_event_count
FROM <resolved SQL table reference> AS e
WHERE e."$part_date" BETWEEN '<partition start>' AND '<partition end>'
  AND e."$part_event" = '<verified event name>'
GROUP BY e."<verified state column>"
```

This pattern assumes the event table provides `"$part_event"`. Use the verified event discriminator, effective time zone, event timestamps and confirmed filters to match the target scope. The partitions must cover that full timestamp window. Quote identifiers and encode SQL string values using the SQL model contract. Reconcile the sum of returned counts with `scope_event_count`; if previewing truncates the groups, retrieve the complete aggregate with `analysis adhoc export` into the run directory. If the scoped aggregate cannot be obtained, report which values or counts remain unverified and route to Step 01's feasibility handling.

### List user tags (cohort source discovery)

```bash
ae-cli analysis user-tag list --project-id <project_id>
```

Use canonical `tag_name`. If `has_more` is true, use `next_offset` to continue discovery. Prefer a matching tag with a verified date type and matching cohort semantics.

---

## 3. Data fetching (Steps 01–08)

For new analyses use `ae-cli analysis adhoc run` or `analysis adhoc export`, with `--definition` carrying the complete model definition. Reuse the project's confirmed time zone and scope. Pass `--zone-offset` only when an explicit override is needed and supported by the target project's time-zone settings.

### Model assignment for this skill

| Step | model_type | Purpose |
|---|---|---|
| 01 | `sql` | Verify observed enum values and counts for the discovery scope |
| 02 | `sql` | Subscription state machine (the platform has no ready-made model) |
| 03 | `funnel` | Conversion funnel |
| 04 | `retention` / `sql` | Cohort time-bucket retention and counts of actual renewal ordinals |
| 05 | `revenue` / `sql` | Cohort revenue inputs and matching window cost and refund aggregates |
| 06 | `revenue` / `sql` | Revenue, cost, and coverage inputs grouped by channel or country |
| 07/08 | `sql` | Diagnostic evidence gathering |

### SQL query (state machine)

```bash
ae-cli analysis adhoc run \
  --project-id <project_id> \
  --model-type sql \
  --use-cache false \
  --definition '{"sql": "<SQL>"}'
```

> When SQL contains single quotes, shell escaping is error-prone — **passing parameters through Python subprocess is the most reliable route**.

**Event-table queries must carry a partition predicate**:

```sql
WHERE e."$part_date" BETWEEN '2026-08-01' AND '2026-08-31'
```

Use the partitions required by the confirmed analysis. When computing a point-in-time state, keep the historical partitions required to establish that state even if they precede the reporting window.

### Funnel

```bash
ae-cli analysis adhoc run \
  --project-id <project_id> \
  --model-type funnel \
  --definition '{
    "time_range": {"mode": "custom", "start_time": "<confirmed start time>", "end_time": "<confirmed end time>"},
    "time_particle_size": "day",
    "funnel": {
      "steps": [
        {"event": "<activation event>"},
        {"event": "<trial event>", "filters": [
          {"event_property_name": "<state property>", "operator": "eq", "values": ["<trial value>"]}
        ]},
        {"event": "<payment event>"},
        {"event": "<first renewal event>"}
      ],
      "window": {"value": 7, "unit": "day"}
    }
  }'
```

- Replace the illustrative grain, steps, and seven-day conversion window with the confirmed analysis. Custom times use `yyyy-MM-dd HH:mm:ss` in the effective time zone.
- Put each stage's conditions in `funnel.steps[].filters` using `event_property_name`. When one event represents multiple stages, apply the confirmed state filter separately to each matching step. For multiple values use the supported operator and confirmed values. Boolean values use `"true"` or `"false"`.

### Retention / renewal

```bash
ae-cli analysis adhoc run \
  --project-id <project_id> \
  --model-type retention \
  --definition '{
    "time_range": {"mode": "custom", "start_time": "<confirmed cohort entry start>", "end_time": "<confirmed cohort entry end>"},
    "time_particle_size": "day",
    "retention": {
      "initial_event": "<subscription event>",
      "initial_filters": [
        {"event_property_name": "<initial state property>", "operator": "eq", "values": ["<first subscription value>"]}
      ],
      "return_event": "<renewal event>",
      "return_filters": [
        {"event_property_name": "<return state property>", "operator": "eq", "values": ["<renewal value>"]}
      ],
      "stat_type": "retention",
      "unit_num": 1,
      "rtn_rate_or_num": "count",
      "groups": [{"field": {"name": "<grouping property>", "type": "user_property"}}]
    }
  }'
```

Key points:

- Put initial and return conditions in `retention.initial_filters` and `retention.return_filters` using `event_property_name`. When a single event represents both stages, set both event names to that event and filter each side to its own confirmed states. An event that represents only one stage can omit the state filter for that side.
- `time_range` defines cohort entry dates. Use the confirmed range at the intended grain, then check the observation horizon and data coverage for each cohort. The illustrated day grain and `unit_num=1` describe D1 only. Time-bucket retention alone cannot establish the Nth successful renewal.
- Use `rtn_rate_or_num=count` and sum numerator and denominator over the same eligible cohorts for an aggregate rate. Use `rate` to display a returned rate directly.
- Use `stat_type=lost` when the confirmed churn metric means absence of the qualifying event in the retention interval.

### Revenue / LTV / ROI

```bash
ae-cli analysis adhoc run \
  --project-id <project_id> \
  --model-type revenue \
  --definition '{
    "time_range": {"mode": "custom", "start_time": "<start>", "end_time": "<end>"},
    "initial_event": {"event": "<confirmed acquisition cohort event>"},
    "pay_event": {"event": "<payment event>"},
    "revenue_metric": {"event": "<payment event>", "aggregation": "sum", "property": "<amount property>"},
    "observation_days": 30,
    "selected_metrics": ["payUsers", "payAmount", "cumPayUsers", "cumPayAmount"],
    "groups": [{"field": {"name": "<channel property>", "type": "user_property"}}]
  }'
```

**`selected_metrics` supports**: `payUsers`, `payAmount`, `cumPayUsers`, `cumPayAmount`, `payRate`, `cumPayRate`, `ltv`, `ltvMultiple`, `rollingLtv`, `roi`

Two hard constraints:

1. **At most 4 metrics per call** — more is rejected. When you need more, query in batches using the **same definition and the same range**, then join back on the cohort or grouping key
2. **Selecting `roi` requires providing `cost_metric`**

> ⚠️ **Verify the metric titles one by one after the response returns.** A successful response does not mean every metric came back — fill in whatever is missing with a follow-up query.

Use model `ltv` and `roi` only as cross-checks when the model's scope and definitions match the confirmed conventions. Collect the corresponding acquisition cohort count, spend, and window revenue and refunds for the report calculations. Step 05 describes when to use grouped SQL for inputs that the revenue model cannot express.

### Formula metrics (ARPPU and similar)

```json
{
  "formula": "amount / users",
  "dependencies": [
    {"alias": "amount", "event": "<payment event>", "aggregation": "sum", "property": "<amount property>"},
    {"alias": "users", "event": "<payment event>", "aggregation": "user_count"}
  ],
  "name": "ARPPU",
  "format": "float3"
}
```

Do not repeat `event` / `aggregation` / `property` / `filters` on a formula metric itself — each dependency carries its own.

---

## 4. Reading existing report definitions

The BI panel `get` **does not return SQL**; you must go through a version:

```bash
ae-cli analysis bi-panel-version get -p <project_id> --panel-id <id> --version-type release
```

The SQL is at `data.worksheet_map[].sqlDefine` in the response.

After substituting parameters it can be run directly:

```bash
ae-cli analysis adhoc run --project-id <id> --model-type sql \
  --definition '{"sql": "<SQL with parameters substituted>"}'
```

Wrapping it in `SELECT * FROM (...)` is a workable way to apply filters.

> Note: the platform does a **full-text scan** of SQL to extract dynamic placeholders, so **a `${...}` appearing inside a comment also raises `INVALID_SQL_PARAMS`**. Do not write `${}` in comments.

---

## 5. Common failures

| Symptom | Cause | Handling |
|---|---|---|
| `QUERY_FAILED` | Event-table query missing the `"$part_date"` partition predicate | Add a bounded partition predicate for the confirmed data scope |
| `INVALID_SQL_PARAMS` | SQL comment contains `${...}` | Remove the `${}` from the comment |
| `Column cannot be resolved` | Cross-project UNION where one project lacks the column | Add `CAST(NULL AS varchar)` |
| Results stuck at zero | Query cache hit | Add `--use-cache false` |
| Metric count rejected | More than 4 `selected_metrics` | Query in batches |
| `roi` errors | `cost_metric` not provided | Add `cost_metric` |
