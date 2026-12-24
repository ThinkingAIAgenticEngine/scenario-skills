---
name: ae-data-acceptance
description: "Use when a user asks to run or interpret AE tracking validation and needs a localized acceptance report with prioritized fixes. Accepts a project ID and existing task UUIDs or a confirmed new check scope. Covers events and user properties, including #lib/#data_source evidence for unplanned events. Requires an uploaded tracking plan. Never modifies the plan or reported data."
---

# AE Data Acceptance v1.2.3

## Language and delivery

Use the language requested by the user, otherwise the conversation language, for confirmations, findings and the final report. Set `locale` to `zh`, `en`, `ja` or `ko` accordingly. Pass the same `--locale "$locale"` to both report generation and validation. Preserve project names, identifiers, source values and technical fields. Write action hints and evidence explanations in that language. Keep the NO_ROWS marker unchanged in input JSON. Deliver the verified Markdown without rewriting its data. For an explicit request for a Feishu document, use the lark-doc Skill only if available and authorized for that destination.

## Use This Skill When

Use when the user asks to run or interpret AE tracking validation and produce the prioritized acceptance report with concrete remediation. The report is organized by handling priority (Required / Recommended / Optional), never by raw API order.

## Directory Guide

| Path | Purpose |
|---|---|
| `references/method.md` | Confirmed classification, evidence, and remediation rules |
| `references/output-contract.md` | Localized report contract (finalized 2026-11-27) |
| `scripts/check_prerequisites.py` | Python and ae-cli environment gate |
| `scripts/normalize_results.py` | Raw `tracking check get` envelopes → normalized results.json |
| `scripts/validate_results.py` | Normalized-result gates for candidates, evidence and complete stages |
| `scripts/build_evidence_sql.py` | Safe latest-10 source-evidence SQL for unplanned events |
| `scripts/generate_report.py` | Deterministic report JSON and localized Markdown |
| `scripts/validate_output.py` | Final contract gate |
| `assets/examples/` | Project 2 examples with raw inputs, normalized results and evidence query configuration |

## Programmatic Guards

| Guard | Script | Trigger | Behavior |
|---|---|---|---|
| Environment | `scripts/check_prerequisites.py` | Step 0 | Missing Python or ae-cli exits 1 |
| Normalization | `scripts/normalize_results.py` | Step 1 | Malformed check envelopes exit 1 |
| Result completeness | `scripts/validate_results.py` | Steps 1-3 | Missing evidence or malformed rows exit 1 |
| Evidence SQL safety | `scripts/build_evidence_sql.py` | Step 2 | Invalid event names, tables, or dates exit 1 |
| Output contract | `scripts/validate_output.py` | Step 4 | Wrong sections, counts, or missing appendix exits 1 |

## Style Conventions

1. Produce the final report in the selected report language using `references/output-contract.md` exactly.
2. Group by problem and property, never repeat the same property issue per event.
3. Write events as `event_name(display_name)`; omit the parentheses when the display name is empty.
4. Explain type mismatches with the AE coercion fallback and branch by data stage (testing vs historical data).
5. Summarize null rates in one summary row when every listed property is at 100%.
6. Attach real `#lib` / `#data_source` evidence for unplanned events; never guess the source.
7. Use ae-cli only for AE access (MCP is deprecated; do not use it), and never modify the tracking plan or data.

## Top-Level Flow

| # | Step | Output | Validation Gate |
|---|---|---|---|
| 0 | Pre-flight | PASS/FAIL | `scripts/check_prerequisites.py` |
| 1 | Obtain check results and normalize | `{workspace}/tmp/results.json` | `scripts/normalize_results.py` + `scripts/validate_results.py --stage candidates` |
| 2 | Attach source evidence for unplanned events | results.json with evidence | `scripts/validate_results.py --stage evidence` |
| 3 | Agent fills judgment fields | Completed results.json | `scripts/validate_results.py --stage complete` |
| 4 | Generate final report | `{workspace}/output/acceptance_report.json` and `.md` | `scripts/validate_output.py` |

## Analysis Framework

### 1. Result Sources

Confirm the tracking plan with `ae-cli tracking plan get --project-id <id>`. **If no plan exists, stop and ask the user to upload one before running a check or producing a report.**

List tasks with `ae-cli tracking check list --project-id <id>` and read results with `ae-cli tracking check get --project-id <id> --uuid <uuid>`. Reuse a task only if the project and scope match the request, its check window matches the target window and the result was generated within the last 7 days. Otherwise a new check is needed. `ae-cli tracking check run` creates a task. Run it only when the user requests a check and confirms the window and threshold.

Event and user-property acceptance use separate tasks. A complete report needs both. With only one task, state which task is missing in the appendix.

### 2. Priority Classification

- **Required**: `unplanned_event` (event reported but not in plan) and `unplanned_prop` (event/user property reported but not in plan). These already produce unconstrained data.
- **Recommended**: `type_not_match_prop` (reported type differs from planned type). Recommendation branches by data stage.
- **Optional**: `over_prop_null_value_threshold` (null rate over threshold), `unreported` (planned event not reported in window), `missing_prop` (planned property not reported). All require business confirmation before action.

### 3. Source Evidence

For every unplanned event, query the event table's latest 10 rows for `#lib` and `#data_source` with `scripts/build_evidence_sql.py`, executed through `ae-cli analysis adhoc run --model-type sql`. Record the observed values verbatim in `evidence`; when `#lib` is empty, report only what `#data_source` proves and state that the specific SDK side cannot be inferred. Table names must come from `ae-cli analysis sql-table list/columns` discovery, never from example suffixes.

### 4. Judgment Fields

Some report cells are business judgment, not deterministic facts. The Agent fills them in results.json after reading the evidence: per-item `action_hint` overrides (e.g. "Send currency if needed for payment analysis") and per-unreported-event `category` (`test` for test/temporary events, `business` for business/system events; heuristics in `references/method.md` §5). Scripts validate the shape; the Agent owns the wording. `category` is required before report generation, and the filled judgment list must be confirmed by the user before Step 4.

## Boundary Statement

This skill is NOT applicable when:

1. Modifying the tracking plan, property types, or historical data is requested; this skill is read-only.
2. Check tasks cannot be listed, read, or run through ae-cli.
3. A raw anomaly dump without priority classification is requested.
4. ID fragmentation is requested; route to the `ae-id-fragmentation` skill. Use ae-event-completeness for volume checks. SDK event order, IP, latency and zone_offset checks are outside this report.

## Degradation Strategy

- If only the event task (or only the user task) is available, generate the report from available results and state the missing task in the appendix.
- If a task returns result_no_data (no data in window), normalize it to an empty detail list flagged no_data; the appendix states that the check ran but no comparable data was available— it is a valid EMPTY result, not a malformed envelope.
- If an unplanned event has no rows in the evidence window, record "NO_ROWS" as its evidence.
- If `check_scope` lacks a time range (user-property tasks), write "No time range returned" in the appendix.
- On ae-cli transport failure, report unavailable evidence and stop dependent steps; do not substitute guesses.

## Verification

- Every anomaly from the raw check results must appear in exactly one priority section.
- Counts in the overview table must equal the section contents.
- Unplanned events must carry real evidence text before report generation.
- The appendix must carry task UUIDs, windows, thresholds, and result statistics.

## Global Conventions

- Store intermediate files in `{workspace}/tmp/` and final reports in `{workspace}/output/`.
- Status values: SUCCESS / EMPTY / ERROR / FATAL.
- Use the exact table references returned by ae-cli discovery; event SQL always includes `$part_date`.
- Any illustrative `event_2` suffix is project-specific. Replace it through discovered table metadata for the current project; never execute the illustrative suffix unchanged.

## Detailed Steps

### Step 0: Pre-flight

**Input**: Local runtime.
**Output**: PASS/FAIL.
**Executor**: Orchestrator.
**Validation gate**: `python3 -B scripts/check_prerequisites.py`.
**Failure handling**: Missing dependency → FATAL; do not start AE access.

### Step 1: Obtain Check Results and Normalize

**Input**: project_id; existing task UUID(s) from `ae-cli tracking check list`, or a user-confirmed new check scope.
**Output**: Raw envelopes in `{workspace}/tmp/` and normalized `{workspace}/tmp/results.json`.
**Executor**: Orchestrator using the `ae-analysis` workflow.
**Validation gate**: `python3 -B scripts/normalize_results.py [--event-json <raw>] [--user-json <raw>] --output <results>` with at least one input, then `python3 -B scripts/validate_results.py <results> --stage candidates`.
**Failure handling**: Ambiguous tasks → ask which UUID; transport or permission failure → FATAL.

### Step 2: Attach Source Evidence

**Input**: Normalized results with unplanned events.
**Output**: results.json with `evidence` filled per unplanned event.
**Executor**: Generate SQL with `scripts/build_evidence_sql.py` for the exact window in `references/method.md` §4 and execute via ae-cli.
**Validation gate**: `python3 -B scripts/validate_results.py <results> --stage evidence`.
**Failure handling**: Stop on discovery or query failure. Report the error separately and leave `evidence` empty.

### Step 3: Fill Judgment Fields

**Input**: Complete-evidence results.json.
**Output**: results.json with `category` filled for every unreported event and optional `action_hint` fields; the filled judgment list shown to and confirmed by the user.
**Executor**: Orchestrator (Agent judgment, script-validated).
**Validation gate**: `python3 -B scripts/validate_results.py <results> --stage complete`, then user confirmation of the filled judgment fields.
**Failure handling**: Invalid category or hint type → correct before continuing; user rejects a judgment → update results.json and re-confirm.

Follow `references/method.md` §5 for the category heuristics. Before Step 4, present every filled `category` and `action_hint` to the user as a compact list and wait for confirmation.

### Step 4: Generate Final Report

**Input**: Complete normalized results.
**Output**: `{workspace}/output/acceptance_report.json` and `.md`.
**Executor**: Orchestrator.
**Validation gate**: `python3 -B scripts/validate_output.py <results> <report-json> <report-md> --locale "$locale"`.
**Failure handling**: Contract mismatch → FATAL; correct the source data or generator before delivery.

Run `python3 -B scripts/generate_report.py --input <results> --output-json <report-json> --output-md <report-md> --locale "$locale"`. Deliver the localized Markdown content.

## Output Contract

Read `references/output-contract.md` before delivery. The five parts are Overview, Required, Recommended, Optional, and Appendix. Empty priority sections are omitted and the overview states the actual counts.

## Self-check

Use the `cli-self-check` approach for independent command verification when needed. Automated checks remain authoritative.

### Pre-flight
- #1/#3 environment and tools — `scripts/check_prerequisites.py`.
- #5 parameters and discovered metadata — `scripts/build_evidence_sql.py`.

### Mid-flight
- #1/#2 result completeness and evidence — `scripts/validate_results.py`.
- #6 normalized result structure — normalization and result gates.

### Post-flight
- #4 required report sections — `scripts/validate_output.py`.
- #6 priority counts, evidence presence, appendix fields — `scripts/validate_output.py`.
- #8 no credentials or raw internal envelopes in the final report.

## Fallback

Use only ae-cli for AE queries. Zero anomalies produce an EMPTY report. State a passing verdict only for checked data with comparable results. If any supplied task has no comparable data, explain the coverage limit.

## Known Pitfalls

| Pitfall | Impact | Prevention |
|---|---|---|
| Listing anomalies in raw API order | Priority is lost | Always classify into the three levels first |
| Repeating one property issue per event | Diluted report | Aggregate events under each property |
| Guessing the unplanned-event source | Wrong remediation | Always run the latest-10 `#lib`/`#data_source` query |
| Treating 100% null rate as a tracking bug | False alarms | Require business confirmation; report only the fact |
| Mixing test events into business events | Wrong follow-up owner | Fill `category` judgment before generation |
| Modifying plan or data during acceptance | Unsafe writes | Remain read-only; report only |
