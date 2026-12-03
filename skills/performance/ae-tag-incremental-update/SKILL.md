---
name: ae-tag-incremental-update
description: Use this Skill when the user asks to create a separate incremental SQL tag from an AgenticEngine（AE） tag that rescans event history, or to build an incremental tag from a new definition. Use a project and tag identifier or a confirmed event rule to deploy the incremental tag, verify its saved result, and guide daily scheduling and downstream adoption. Covers first/last occurrence, cumulative count or amount, and extrema. Rolling windows, distinct counts and general report queries require a different workflow.
metadata:
  version: 1.5.1
---

# Incremental updates for AE tags

Use this workflow when an AE analyst wants to keep a tag's meaning while reducing recurring event scans inside the tag engine via `ae-cli`. A daily run merges the new tag’s completed prior-day version with one business day of events. Initialization may require one historical scan. Release targets are AE 6.0 and 6.1. Check the installed host's command and parameter support before applying changes. For DataOps warehouse snapshots of local inputs, use `ae-tag-dataops-optimization`. For existing cross-source tags or inputs, identify the upstream dependency and stop this local SQL tag workflow.

## 1. Identify the tag and requested outcome

- **Prerequisites:** Local `ae-cli` availability and read/write permissions for the target project and query cluster.
- **Input:** For an existing tag, its detail link or project and exact tag name; for a new tag, the project, subject and business rule.
- **Output:** Verified environment status, target scope, and authorization boundary (live deployment vs. SQL-only design).

A conversion request authorizes creating a separate incremental tag and verifying its saved result. Treat the source tag as read-only throughout. Supply SQL alone when requested or when live execution is blocked. Honor requests for design only.

Run `python3 scripts/check_environment.py`, then verify `ae-cli` project and query-cluster access using the [command and access guide](references/setup-guide.md). Group missing inputs into one question after discovery. Ask about a downstream switch or schedule when that decision arises and existing authorization does not cover it.

## 2. Capture the tag contract

- **Input:** Confirmed project ID, query cluster, and source tag identifier or business rule.
- **Output:** Verified contract covering identity, rule, time semantics, state tables, and operations.

Record each fact and its source. For a migration, inspect the saved definition and schedule via `ae-cli`. For a new rule, resolve the project entity and its ID field, define the tag time mode and start date, and use the confirmed rule for the baseline and reconciliation. For both paths, discover tables for SQL-tag use (`--usage tag_cluster`) and inspect their columns.

| Required fact | What to resolve |
|---|---|
| Identity | Project, query cluster, tag ID and name, subject, entity ID, key on both inputs and native output type |
| Rule | Event, value expression, filters, first/last ordering, tie and null handling, aggregation and fixed start date |
| Time | Event timestamp semantics, offset units and missing-offset behavior, tag timezone, run date, partition-date semantics |
| State | Saved result table, typed value column, latest successful run, coverage cutoff, retention and available history dates |
| Operations | Current refresh mode, schedule and timezone, active consumers, access for discovery, query and any authorized writes |

An empty event day is valid. Coverage and a trustworthy baseline matter more than row count. Separately report when a sample category has no members.

## 3. Choose a merge that can be replayed

**Before generating SQL, establish the tag’s timezone or time mode.** Use the saved mode for a migration and the confirmed mode for a new rule. Use it to define business day D, the D−1 snapshot cutoff, event-day membership and reconciliation. Resolve the project timezone only when the tag inherits it. Preserve event-local semantics when selected. Record the scheduler timezone separately and use its actual value when quoting a refresh time.

1. Identify the **new tag** by ID and name. Bind exactly one completed historical version whose values cover through **D−1**. Verify the mapping from the stored version key to the last covered business day, including the effect of the schedule and timezone.
2. Bind event details to **D only** using the editor’s single-day parameter. For a run on November 21 at 04:00 in the source tag’s fixed timezone, D is November 20 and the input tag covers through November 19. Physical partitions may include adjacent local dates to capture that one business day.
3. Inspect the generated SQL before deployment. Reject a latest/current result read, a maximum-version shortcut, an old-tag state read, or a daily calendar starting at initialization. The scheduled query must stop on a missing or ambiguous baseline before it publishes a result. For an empty baseline, require evidence of a completed version.
4. Merge by subject using the original aggregation below. The first run and every retry for D must bind the same version key and event day. Use historical scans only for initialization, explicit recovery or independent reconciliation.

| Tag rule | Required state and merge |
|---|---|
| First or last occurrence time | Store the timestamp. Merge the old and daily timestamps with MIN or MAX in the original time basis. |
| Property on first or last event | Select the daily value by event order. If comparing overlapping or out-of-order periods, persist the winning timestamp and any tie-breaker with the value. Source priority alone is valid only when the ordering of both windows guarantees the winner. |
| Count or cumulative amount | Combine a baseline through D-1 with the contribution for D exactly once. Use the verified prior-day version as the immutable baseline. A retry must produce the same total. |
| Minimum or maximum value | Merge the daily and saved extrema in the original value type. Overlapping input is safe for repeated identical values. Handle source corrections or deletions by rebuilding affected state. |

Rolling windows need expiring state. Exact distinct counts need membership or equivalent mergeable state. Exact late corrections outside the scanned partitions require a replay or correction path. If evidence or state is insufficient for the requested guarantee, explain the additional requirement before generating deployment SQL.

## 4. Initialize and switch

1. Establish the baseline's inclusive start and exclusive end in business time. Verify the old snapshot against the same cutoff, or calculate a baseline over retained data. Select a historical version only after confirming its date semantics. Record the earliest available coverage.
2. Use [SQL patterns and verification](references/sql-and-verification.md) to produce complete, project-specific initialization and daily SQL. Verify that the first processed day directly follows the baseline. Fill any missing days before cutover.
3. Choose the requested target name, `<source_tag>_inc` for a migration, or a name derived from the new rule. Check the project for that exact name before creating it. On a retry, resume the verified target for this request by ID. If an unrelated tag owns the name, select an unused suffix and report the chosen name. For a migration, tell the user that existing consumers will need to switch references. Create the new SQL tag with the resolved entity and time mode, record its ID, and reconcile its **saved** baseline. Persist and verify the required dated baseline before applying the daily definition.
4. Expose the daily business-date selection in the SQL tag editor via a saved `part_date` parameter, normally `${PartDate:date1}` set to yesterday. Derive the business interval and its covering partitions from that selection. Test a second date and verify the saved parameter after deployment. Keep full-history queries in initialization or independent verification. Inspect the execution plan when available and distinguish expected pruning from measured scans.
5. After saving the daily definition, poll any submitted computation until it succeeds and the refresh time advances. If the save did not start a run, refresh the tag and poll it before comparing results.

## 5. Verify, schedule and migrate

Compare the persisted incremental result with an independent full computation through the same closed day. Require zero duplicate keys, zero unexplained missing or extra subjects, and zero unexplained value differences. Verify native value types and valid zero, false, empty string or empty-array values. Test a historical subject with no event, one with a new event, and a new subject. Record the exact prior version and its cutoff. Reconcile that version before and after replaying D. Verify both saved runs against the same independent full result; matching final counts alone cannot establish which version was read.

After the first incremental run and same-day replay pass reconciliation, recommend daily refresh and propose a concrete time in the verified scheduler timezone, such as 04:00. Once the user accepts or supplies a time, [verify the first run’s input version and enable daily refresh and backups](references/setup-guide.md#daily-automatic-refresh). Proceed directly when the user has already authorized a time, and honor an explicit choice of manual refresh.

If a comparison fails, check the subject key, type, cutoff, physical partition coverage, time conversion, ties, nulls and late arrivals. If a write times out, inspect the stored definition and last successful run before retrying. On a missed day, establish the last successful checkpoint and [replay the gap with explicit business dates](references/setup-guide.md#dated-history-refresh). Run the same comparison before resuming.

Inventory consumers before switching them. When governance access is unavailable, record dependency status as unknown. Switch only authorized consumers and verify their values. For rollback, confirm the original tag covers the required cutoff before redirecting migrated consumers to it. Report any coverage gap.

## 6. Deliver the result

- **Result.** Link the tag and report the last verified business day and the saved-result comparison.
- **Downstream action.** For a replacement, name the old and new tags. Existing reports, cohorts and tasks must switch their reference to use the new result. Identify confirmed switches and remaining consumers. If the inventory is unavailable, tell the user which old tag to search for.
- **Refresh.** Give the verified daily time and timezone, or ask “建议每天 04:00（<已核实的调度时区>）自动更新，计算前一业务日。按这个时间开启吗？” using the proposed time and verified scheduler timezone. For manual operation, give the next refresh date and the business day it covers.

Highlight any discrepancy, coverage gap or pending decision that affects use. Attach or link the SQL, reconciliation evidence and rollback steps.
