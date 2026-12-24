---
name: ae-id-fragmentation
description: Diagnose AE ID fragmentation in batches when users ask to confirm split accounts, audit server events missing distinct_id, trace first account records, or recheck a fix. Use event co-occurrence and current user bindings, distinguish verified causes from missing evidence, and deliver per-account results, verification SQL and getDistinctId guidance. Read only. Excludes historical repair, broad anomaly screening and pairs without event co-occurrence.
---

# AE ID Fragmentation v1.6.1

Use for bounded, project-wide Account ID and Distinct ID checks, source audits and post-fix comparisons. For a single profile, multiple roles, guest flows or general binding questions, use the general user ID binding diagnosis workflow. Do not merge profiles, rewrite events or promise historical recovery.

Read [detection and normalization rules](references/method.md) before querying and [the report contract](references/output-contract.md) before delivery. Run scripts from the Skill directory. Keep each run in a fresh, access-controlled workspace with `tmp/` and `output/` subdirectories. The examples in `assets/examples/` use synthetic IDs and table names.

## Language and delivery

Use the language requested by the user, otherwise the conversation language, for confirmations, findings and the final report. Set `locale` to `zh`, `en`, `ja` or `ko` accordingly. Pass the same `--locale "$locale"` to both report generation and validation. Preserve project names, identifiers, source values and technical fields. Keep status codes, SQL and filenames unchanged. Mask identifiers in conversation. Deliver the verified Markdown without rewriting its data.

## 0. Check the environment and permissions

Run `python3 -B scripts/check_prerequisites.py` for Python 3.9+ and ae-cli availability. Follow the `ae-analysis` workflow for all AE access. Verify the active project, read access to the event and user tables, SQL execution and export access when required. The local check cannot confirm permissions. Stop dependent analysis on missing access or query failure. Report the limitation and request ID without credentials or raw error envelopes.

## 1. Confirm scope and discover metadata

1. Confirm the project and dates. With no dates supplied, offer today and the two preceding days as concrete dates in the project clock. For a recheck, obtain the exact fix timestamp and a window with post-fix coverage. Normalize timestamps to the same confirmed project clock before comparison. Use `YYYY-MM-DD HH:MM:SS[.ffffff]`. Resolve unknown time zones with the user.
2. Discover the exact quoted `sql_reference` (legacy `table_ref`) and authorized columns. Use the same project and usage for both calls. Follow `next_offset` for additional table pages.

```bash
ae-cli analysis sql-table list --project-id "$project_id" --usage analysis
ae-cli analysis sql-table columns --project-id "$project_id" --table-ref "$table_ref" --usage analysis
```

3. Check event fields `$part_date`, event name, event time, `#account_id`, `#distinct_id`, `#user_id`, `#lib`, `#data_source` and `#zone_offset` for sequence SQL. Device ID is optional. Check user fields `#account_id`, `#distinct_id`, `#user_id`, `#reg_time` and `#active_time`. Stop when required metadata is unavailable or ambiguous.
4. Run the source distribution query in [method.md](references/method.md). Confirm server and client sources from actual data. Unknown sources need investigation. A verified client-only window permits skipping the server audit. Confirm that the window contains relevant events and disclose missing coverage. An empty or inaccessible partition cannot establish project-wide health.
5. Save `tmp/config.json` following `assets/examples/config.json` or `recheck-config.json`. Use the exact discovered names. Set `device_id_column` to null if unavailable. The builder can default both dates from the local calendar when it matches the project. Persist the confirmed dates in the configuration used for every query and report.

## 2. Detect splits and audit server events

Run the fixed [SQL template](references/fragmentation-detection.sql) via the builder. Every event query must include `$part_date`. Never substitute a screening query or infer a split from event counts alone. For the commands below set `tmp` and `out` to the run's absolute temporary and output directories.

```bash
python3 -B scripts/build_queries.py --config "$tmp/config.json" --query-type detection --output "$tmp/detection.json"
python3 -B scripts/build_queries.py --config "$tmp/config.json" --query-type server-audit --output "$tmp/audit.json"
```

For every recheck, also run `python3 -B scripts/build_queries.py --config "$tmp/config.json" --query-type coverage --output "$tmp/coverage.json"` and execute the generated definition. Copy the returned integer `post_fix_account_events` into results, including zero. Never substitute zero for a failed query.

Omit the server audit only for `server_audit_skip=true`. In rechecks the detector filters account registration time and the audit filters event time. Both must be strictly after the fix. A split requires co-occurrence plus two distinct user IDs on current pure account and visitor records, with neither identifier bound elsewhere.

For every SQL definition, pass the generated `{"sql":"..."}` JSON to the SQL model. Map `title` and `rows` by index. If `has_more=true`, export the same definition in the same project and query context. For full results, export directly. Read the downloaded artifact, preserve its matching run and artifact IDs, and never use preview counts or an export descriptor as data.

```bash
ae-cli analysis adhoc run --project-id "$project_id" --model-type sql --definition "$(cat "$definition")"
ae-cli analysis adhoc export --project-id "$project_id" --model-type sql --definition "$(cat "$definition")" --artifact-format jsonl --output "$artifact"
```

Copy the config into `tmp/results.json` and add `split_rows` and `server_missing_rows` according to [method.md](references/method.md). Keep the audit even when no pairs match. For skipped audits supply an empty array. Run `python3 -B scripts/validate_results.py "$tmp/results.json" --stage candidates`.

## 3. Verify the registration-time evidence

For each distinct candidate account, use its own registration partition, including dates outside the initial window. Preserve every matching event and confirm historical sources independently. An empty successful lookup alone never proves a user-property write. An inaccessible partition is an error.

```bash
python3 -B scripts/build_queries.py --config "$tmp/config.json" --query-type cause --account-id "$account_id" --reg-time "$reg_time" --output "$tmp/cause.json"
```

Execute and normalize each definition before reusing the output path. Record one `cause_checks` entry per account. Provide `property_evidence` only when an authorized write record matches the account, user, registration time and explicitly missing visitor ID. Otherwise preserve unresolved attribution as `insufficient evidence for attribution`.

For nonempty splits, save the unique account and visitor pairs as a JSON array of objects with string `account_id` and `distinct_id` fields. Generate and execute the timing query, then populate `pair_timing` using the three-field mapping in [method.md](references/method.md). Window event times cannot establish ingestion order. When splits are empty use empty arrays for checks and timing.

```bash
python3 -B scripts/build_queries.py --config "$tmp/config.json" --query-type pair-timing --pairs "$tmp/pairs.json" --output "$tmp/timing.json"
python3 -B scripts/validate_results.py "$tmp/results.json" --stage complete
```

Skip only the pair-timing command when there are no pairs. Validate the complete result in all cases.

## 4. Generate and verify the report

```bash
python3 -B scripts/generate_report.py --input "$tmp/results.json" --output-json "$out/id_fragmentation_report.json" --output-md "$out/id_fragmentation_report.md" --locale "$locale"
python3 -B scripts/validate_output.py "$tmp/results.json" "$out/id_fragmentation_report.json" "$out/id_fragmentation_report.md" --locale "$locale"
```

The generator merges accounts and automatically writes one SQL file per final finding to `output/sequences/`. Do not generate files from raw candidates. The final gate checks every filename and SQL statement, including empty output. Correct invalid input and rerun in a fresh directory on failure. Never remove unrelated user files.

Deliver the six-section localized report with the date scope, evidence gaps, server audit, remediation and recheck criteria. Keep full IDs and generated SQL in authorized local files. Mask identifiers in conversation. Count every confirmed pair even if its cause is excluded. `EMPTY` denotes no splits within coverage. A recheck with zero post-fix account events returns `INSUFFICIENT_DATA` and must not claim a successful fix. Server gaps may still require remediation. A failed or incomplete query cannot yield `EMPTY`.

## Offline checks

Run `python3 -B scripts/test_fragmentation.py -v` for synthetic regressions. Use `assets/examples/results.json` for the full report and `no_split.json` or `recheck-no-split.json` for empty reports. These fixtures require no live project.
