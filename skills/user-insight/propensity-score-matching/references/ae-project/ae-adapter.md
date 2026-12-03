# AE Input and Extraction

## Verify the project

Resolve the intended host and accessible AE project with the current `ae-cli` project workflow. Read the command reference for `analysis adhoc export` and the SQL model before building the query. Verify the AE tables, identity, partition fields, treatment indicators, baseline properties, outcome, and timezone.

Use verified AE project tables with the required data. The SQL file is a query definition. Review all relation references and CTEs to confirm AE project scope. A SELECT prefix alone cannot establish provenance. Use the platform's read-only analysis execution under the intended project's authorized account.

## Shape one complete extraction

Build one row per eligible user in AE. Project only the ID, binary treatment, selected baseline variables, optional outcome, and `COUNT(*) OVER () AS psm_total_rows` after building the full eligible cohort. The count detects an incomplete or capped export. Use a string ID to preserve large numerical identities through serialization. Keep null fields present.

```sql
WITH eligible_users AS (
    -- Replace this body with the verified AE project query.
    SELECT user_id, treatment, baseline_activity, outcome
    FROM verified_ae_user_cohort
)
SELECT CAST(user_id AS VARCHAR) AS user_id,
       treatment, baseline_activity, outcome,
       COUNT(*) OVER () AS psm_total_rows
FROM eligible_users
```

Resolve the actual AE table before use. Apply verified event-table date partitions and matching event-time bounds. Aggregate and filter early. Preserve the full eligible cohort and distinguish verified zero outcomes from missing follow-up.

## Execute and reconcile

The runner submits one `ae-cli analysis adhoc export` under the verified host/project and requests JSONL. The CLI waits for completion and downloads the artifact. The runner verifies terminal state, byte count, complete cohort totals, and field presence. The temporary transfer is removed after processing. There is no file import option.

The parser accepts flat JSONL rows and AE row records whose user fields are under `data`. Leading schema and metadata records are excluded from the cohort count. Any error or partial-result record blocks matching.

If the endpoint lacks the export contract, report the capability gap. After a local timeout inspect the returned run ID before considering a rerun. This runner submits new analyses only. Use the documented AE wait workflow to inspect an interrupted run.

For large cohorts, check the configured SQL export ceiling. If the complete cohort exceeds it, agree on defensible AE-side time or eligibility strata and analyze each as a different comparison. Avoid transferring raw event history.

Read `source` and `timing_seconds` in `report.json`. End-to-end time includes AE queue, query, transfer, and local computation. Use the bundled sensitivity option to compare calipers with one query and one fitted model.

For separately requested and authorized AE write-back, verify the destination, identity mapping, and exact import semantics.
