# Acceptance Classification and Reporting Rules

## 1. Result Sources

- Discover check tasks with `ae-cli tracking check list --project-id <id>`; read results with `ae-cli tracking check get --project-id <id> --uuid <uuid>`.
- Run a new acceptance with `ae-cli tracking check run --project-id <id> --check-scope <json> [--result-scope <json>]`; the time window and null-rate threshold must be confirmed by the user first. Parameter templates (from real task structure):

Event acceptance:
```json
{
  "check_scope": {
    "has_empty_check": false,
    "prop_null_value_threshold": 100,
    "start_time": "YYYY-MM-DD 00:00:00",
    "end_time": "YYYY-MM-DD 00:00:00",
    "check_data_types": ["event_data"]
  },
  "result_scope": {
    "event_results": ["unreported_event", "unplanned_event", "unplanned_event_prop", "missing_event_prop", "type_error_event_prop"]
  }
}
```

User-property acceptance:
```json
{
  "check_scope": {
    "has_empty_check": false,
    "prop_null_value_threshold": 100,
    "check_data_types": ["user_data"]
  },
  "result_scope": {
    "user_results": ["missing_user_prop", "unplanned_user_prop", "type_error_user_prop"]
  }
}
```
- Event acceptance (`check_data_types: ["event_data"]`) and user-property acceptance (`check_data_types: ["user_data"]`) are separate tasks. A complete report needs both; with only one, still produce the report and note the missing task in the appendix.
- Result structure (observed):
  - Events: `check_result.event_results[]` with `result_type` in success / abnormal / unreported; anomaly details in `details[]` with `error_type` in unplanned_event / unplanned_prop / missing_prop / type_not_match_prop / over_prop_null_value_threshold; `prop_null_rates[]` carries per-prop null rates.
  - User props: `check_result.user_result.user_prop_details[]` with `result_type` in success / abnormal; `details[].error_type` in unplanned_prop / missing_prop / type_not_match_prop.
  - A task whose `check_result_type` is `result_no_data` means no data in the window: normalize to an empty detail list flagged `no_data`; the appendix states the task ran but the window had no data. It is a valid EMPTY result, not a malformed envelope.

## 2. Priority Classification (fixed; no new levels)

| Level | Error types | Rationale |
|---|---|---|
| Required | unplanned_event, unplanned_prop (event/user props) | Real data already exists outside plan governance; must be closed |
| Recommended | type_not_match_prop | Type mismatch affects analysis; handling branches by data stage |
| Optional | over_prop_null_value_threshold, unreported, missing_prop | Not direct proof of a tracking defect; business confirmation required first |

## 3. Presentation Rules

- Count each property once per problem. When type or null-rate facts differ, retain each event's values in `events[].facts` and show the differences in the same row.
- Events render as `event_name(display_name)`; drop the parentheses when the display name is empty.
- Null rates may follow prop names; when every listed prop is at 100%, add one summary row at the table end instead of repeating per row.
- Type mismatches must explain the AE coercion fallback: planned text / actual number — "123" coerces into storage, non-coercible content like Chinese numerals must be fixed; planned number / actual text — converting to text works, or unify with a virtual property.
- Type handling branches by data stage: during testing, fix directly with the secondary-development tool (historical values may become NULL); with historical data, convert via virtual property to the planned type, and ensure future data passes coercion (un-coercible content still needs fixing).
- Unreported events are classified `test` vs `business` (Agent fills `category`); unreported does not prove missing instrumentation. The fixed action: 1. check whether the event fired inside the acceptance window; 2. confirm instrumentation with engineering.
- No re-check checklist.

## 4. Source-evidence Rules

- For every unplanned event, run the latest-10 query from `scripts/build_evidence_sql.py` through ae-cli. Include both field names `#lib` and `#data_source` and their observed values in `evidence`. For a successful query with no rows, write exactly `NO_ROWS`. Stop on query failure.
- Match the acceptance window exactly. Supply `start_time` (inclusive) and `end_time` (exclusive) as `YYYY-MM-DD HH:MM:SS` in the event time zone. Use the date-only `start_date` and `end_date` (both inclusive) only for confirmed full days. Never widen a partial day to a full day.
- When `#lib` is empty, state only what `#data_source` proves (e.g. REST API ingestion) and say explicitly that the SDK side cannot be inferred; never guess the source.
- Table names must come from `ae-cli analysis sql-table list/columns` discovery; event queries must carry `$part_date`; example suffixes must never be executed unchanged.
- Unplanned user props carry the acceptance error_type (e.g. unplanned_prop) as evidence; no SQL needed.

## 5. Judgment Fields (Agent writes, scripts validate shape)

- `action_hint` (optional): business-specific override of the default action, stating when a change is needed.
- `category` (required for unreported events at the complete stage): `test` for test/temporary events, `business` for business/system events. Heuristics:
  - Test-looking names (test/asdf/ttt patterns, random characters) → `test`
  - Clear business meaning, or ta_/te_ prefixed system events → `business`
  - When unsure, fill `business` and flag the uncertainty to the user at delivery confirmation
- After filling judgment fields and before report generation, show the filled `action_hint` / `category` list to the user for confirmation; on changes, update results.json before generating.

## 6. Tool Boundaries

- Read-only diagnosis: never modify the tracking plan, property types, or historical data.
- When a query returns `has_more=true`, use the ae-cli export path for the full result.
- Appendix carries scope, UUIDs, thresholds, and statistics; the first page goes straight to objects, counts, and actions.
- The interpretation reference is the internal doc named Validation Results Guide, cited by name without a link.
