# AE ID fragmentation detection and localization

## 1. Identification and scope

AE assigns user identities according to the state of both identifiers when it receives a record. A new visitor may bind to an existing account. When both identifiers already have their own mappings, later co-occurrence does not retroactively combine them. A new device, an early account-only record or several roles on one device require context.

See the [user identification rules](https://docs.thinkingdata.cn/ta-manual/v4.1/installation/pre_installation/user_identify.html). Confirm the project's account and visitor design before interpreting an intentional guest-only, role-based or server-only path as a defect.

Confirm inclusive partition dates before running. The default covers today and the preceding two days. Observe the requested project clock consistently. Explicitly identify windows with no relevant data, missing partitions, incomplete exports or expired history. A single qualifying pair can establish a finding for that pair. Do not use a universal event-count threshold or extrapolate a small sample to the whole project.

## 2. Confirm the current mapping

Use `scripts/build_queries.py --query-type detection` with [the fixed template](fragmentation-detection.sql). Use tables discovered through `ae-cli analysis sql-table list/columns --usage analysis`. Project suffixes in comments and examples are illustrative.

The event table supplies co-occurrence within the requested `$part_date` range. Check all conditions using current user records.

1. The account has a pure account-only record and no record bound to another visitor.
2. The visitor has a pure visitor-only record and no record bound to another account.
3. Both sides have different, nonempty user IDs.
4. The two identifiers co-occurred on at least one event in the window.

Keep counts and first and last co-occurrences as supporting evidence. When either side has a different binding, use the general binding diagnosis workflow to examine the design. This template does not cover property-only pairs.

## 3. Discover and audit sources

Run the following query over each authorized window. Replace the table reference and date placeholders with discovered and validated values. Check the full result before classifying sources.

```sql
SELECT "#lib", "#data_source", COUNT(*) AS cnt
FROM <discovered event table>
WHERE "$part_date" BETWEEN '<start>' AND '<end>'
GROUP BY "#lib", "#data_source"
ORDER BY cnt DESC
```

- Copy confirmed server libraries verbatim into `server_lib_values`. List verified client libraries in `client_lib_values`. Never copy example SDK names to a real project.
- `Restful_API` and `Import_Tools` identify server ingestion even with NULL or empty `#lib`. Record additional verified server-exclusive channel names in `server_data_sources`. For a source-only project, provide the observed channels in that array and set `server_lib_values` to `[]`. Never classify a shared channel as exclusively server-side.
- Resolve ambiguous window sources with the project owner before reporting full audit coverage. Do not skip an audit based on missing SDK names or an empty query. Only a verified client-only window uses `server_audit_skip=true` with empty window server lists. Continue split detection and historical localization.
- The audit counts NULL or empty visitor IDs by event, library, channel and available device ID. Retain counts, example account, first and last times. With no device field set `device_id_column=null` and disclose the missing dimension.
- Verify classification again for registration-time records outside the window. Inspect the returned `data_source` and `lib`, and rerun the distribution for that partition if necessary. Add independently confirmed historical server libraries to `historical_server_lib_values` in results. This list applies only to attribution. Confirmed historical clients may be added to `client_lib_values`. Unknown SDKs must never silently become client exclusions.

## 4. Verify registration-time evidence

Read account-side `#reg_time` from the current user table. Query the account on its own registration date partition with exact event-time equality. Preserve all matching rows, null fields and fractional seconds. Use the same project clock for SQL literals, results and fix time. Resolve offsets before supplying local timestamps. Never replace registration time with active time.

A registration timestamp anchors the lookup. It cannot by itself prove the first-ever write or ingestion order. Check retention, late events, time zones and precision before assigning a cause. If access or execution fails, stop dependent work. A successful empty lookup leaves attribution unresolved unless positive property evidence exists.

Apply these rules to the entire matching batch, in order.

1. Keep every confirmed server event missing the visitor ID as evidence for `server event missing a visitor ID`. Other simultaneous events remain in JSON for context.
2. Assign `user property write missing a visitor ID` only with an independently verified account-side property write at the exact registration time and explicit NULL or empty visitor ID. Use an authorized AE read or an already supplied verified record. Never infer this from an empty event array.
3. Without a qualifying write, an empty batch or an unclassified source missing the visitor ID remains in findings as `insufficient evidence for attribution`. This is an evidence status with no confirmed cause label.
4. If all events carry a visitor ID or only verified clients lack it, retain the evidence in `excluded_accounts` and omit the account only from the server/property findings. Keep it in the split totals. Do not attribute events carrying the visitor ID to a missing-ID cause.

## 5. Initial check and recheck

In initial mode use the requested partition range. In `check_mode=recheck` supply `fix_time` down to seconds and preserve available fractions. The detector requires account-side `#reg_time > fix_time` and the server audit requires event time strictly greater than the same cutoff before aggregation. Equal timestamps are excluded. Historical context and pair timing remain descriptive. The coverage query counts post-fix events with a nonempty account ID in the window. Record `post_fix_account_events` for every recheck. Zero means insufficient coverage.

Require unique audit groups by event, library, channel and available device, with both endpoint times inside the window. Each in-window server cause must match the audit group and its times and count. A skipped audit is inconsistent with in-window server events. Preserve historical evidence outside the window separately.

Measure new split accounts and missing server events separately. Both targets are zero within coverage. Fixing future reports does not merge historical records. For proven missing visitor IDs, obtain the visitor ID with `getDistinctId` on the client, pass it to the server and include it on server events and user properties. Prioritize the earliest account-bearing records and affected events.

## 6. Normalize results

Start with the validated configuration, including real table names and event columns, then populate these fields. Keep string IDs verbatim and numeric counts as integers. Align columns by the returned title and row index. When a preview has `has_more=true`, use the matching full export.

| Field | Source and required data |
|---|---|
| `split_rows[]` | One row per unique `account_id` and `distinct_id`, with `acc_side_user_id`, `dis_side_user_id`, `acc_side_reg_time` and available supporting columns |
| `server_missing_rows[]` | Map `event_name`, `lib`, `data_source`, `device_id`, `missing_event_count`, `affected_account_count`, `example_account_id`, `first_missing_time` and `last_missing_time` by name. Use an empty list for a skipped audit |
| `cause_checks[]` | One entry per account. Keep `account_id` and `events[]` with event name, event time, lib, data_source, account_id, user_id, device_id and distinct_id, including nulls. Preserve every matching event. Use `events: []` only for a successful empty lookup |
| `cause_checks[].property_evidence` | Optional. Include the observed `account_id`, account-side `user_id`, `write_time`, explicit `distinct_id` and a non-sensitive `source` reference. Omit the object when unverified |
| `pair_timing[]` | Exactly one row per candidate pair. Include the two IDs and all three fields below. Use null for an unobserved solo time |

The timing query returns `metric`, `account_id`, `distinct_id` and `first_time`. Map `did_solo` by visitor to `did_solo_first_time` and `aid_solo` by account to `aid_solo_first_time`. Map `co_occur` by the exact two-column key to `co_occur_first_time`. Keep only candidate pairs. Every candidate must have a co-occurrence. Never split a composite string to recover IDs.

## 7. Window scenarios and manual verification

Validate all three times against the window. If first co-occurrence precedes any observed solo time, mark inconsistent timing. If it ties with a solo time and no solo time is later, mark undetermined. Otherwise compare the two earliest solo event times. Visitor first is Scenario 1, account first is Scenario 2, equal times are simultaneous. If one side is absent, disclose the missing side. With both absent, report undetermined. These labels describe event times within the window. For ingestion order, confirm server receipt times or authorized ingestion evidence separately.

Use the final JSON's `sequence_file` to inspect each finding. The shared sequence builder normalizes valid `#zone_offset` values from −12 to +14 to UTC0, falls back to recorded time for invalid values and sorts the first 200 events. Narrow the date range for longer histories. For manual regeneration use `--query-type sequence --pairs <pairs.json> --account-id <id>` with the same config and output argument. Deliver only the files automatically generated for final findings.
