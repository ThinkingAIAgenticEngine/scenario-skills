# Project Configuration and Read-Only Preparation

Keep customer configuration in a separate working directory, for example `cases/<case>/project.json`. Suggested fields:

```json
{
  "mode": "prepare",
  "host": "Environment root URL supplied by the user",
  "project_id": null,
  "entry_url": "Original URL supplied by the user",
  "space_code": null,
  "source_sql_path": "Local original SQL path",
  "template_path": "Original Excel path supplied by the user",
  "template_compatibility": "unverified",
  "candidate_tables": [],
  "report_id": null,
  "assets": [],
  "remote_config_writes_allowed": false
}
```

For each assets entry, record asset_type, source_id, source_name, includes_today (yes/no/unknown), today_data_confirmation, target_type, target_id, and status. report_id exists only for legacy compatibility. Without execution authorization, retain mode=prepare and remote_config_writes_allowed=false.

For execution, also record the production-table resource group, authorization scope, target project, and ACTIVE readback evidence; follow [Production Table Authorization](table-authorization.md). Record the original time zone, project default, and effective query time zone. Follow [Time-Zone Parameters and Computation State](asset-routing.md#time-zone-parameters-and-computation-state) for cluster/tag parameter restrictions. If no project template is provided, use `assets/cross-source-template.xlsx`, read the right-side instructions, and follow [Exact Excel Format](cross-source.md#exact-excel-format-and-generation-checks).

null means unverified; never pass it literally as a CLI argument. Do not set a customer's host as the global default. Pass `--host` explicitly on each remote command. Treat IDs extracted from page routes as candidates until verified through project capabilities or metadata. An Analysis Board ID is not a report ID.

## Discover Processed Tables

After reading ae-dataops and its table reference:

1. `ae-cli dataops_repo +list_spaces --host <host>`: adopt the sole workspace if only one exists. Otherwise use business evidence to identify it or ask.
2. `dataops_datatable +dict_search_tables --spaceCode <space> --search <关键词> --maxResults 50 --host <host>`: search by business name, fields, and task names first. No keyword match does not prove absence. Expand the catalog search within bounds if necessary and check hasMore.
3. `dataops_datatable +get_table_detail --spaceCode <space> --tableName <真实表名> --manageMode TASK_ENV --entityType TABLE --host <host>`: distinguish DEV/PRODUCT and record the actual production database table, fields, and partitions.
4. For lineage evidence, read `dataops_flow +list_flows` and `+get_flow_overview --env PROD` only, after their references. overview exposes status, tasks, parameters, and similar information; do not claim it supplies processing SQL. Field comments and successful tasks do not prove semantic equivalence or complete historical-partition coverage.

## Analysis-Side Reads and Local Drafts

- Discover environment capabilities with `capability search cross_source_config --domain metadata --project-id <id>` and inspect.
- Use `metadata.cross_source_config.list` to read route_code, source table, asset lists, configuration details, and validation state. Complete pagination before reporting that no matching route exists. Historical validation state is not evidence of validation in this run.
- Inspecting `analysis.report.create` or similar capabilities verifies the contract, not successful creation or final write permission. Discover and read the exact original report when needed; do not guess its ID.
- Candidate event mappings must specify entity ID, event name, business date/partition, time zone, metrics, and filter dimensions. Converting a business date to timestamp is a candidate expression whose time semantics must be verified.
- For Distribution Analysis, verify per-user aggregation, aggregation across days, rounding, bucket endpoints, the zero-value population, and user filters. If equivalence cannot be established, keep SQL as a candidate rather than claiming either path is complete.
- Read Excel headers, validation prompts, type enums, and extension structures. Leave an unclear template intact. Standard ZIP/XML inspection can avoid losing extensions through a library save. Verify target-version compatibility before import.

Preparation output contains local project configuration, input structure, candidate field mappings, definition differences, and open questions only. Explicitly state that platform configuration and data reconciliation were not executed. If processing logic is missing, finish what can be established without silently changing original metric definitions based on suspicion.

## Processed Table and Task Gaps

When no relevant DataOps task is found, deliver actual findings and recommendations, not development work. Inspect only the authorized workspaces, tables, and visible Workflows read-only. Record search scope and permission limits. Not found does not mean nonexistent; do not traverse unrelated workspaces broadly to find a task.

| Verified situation | Handling and recommendation |
| --- | --- |
| A suitable table exists but no related task was found | Explain that it may be produced by external Sync, manual maintenance, or another pipeline. Confirm its actual source, owner, coverage, and refresh method. Do not assume it is unusable or guess its origin. Continue if the known scope satisfies this validation; pause affected assets if today's continuity or semantics remain unknown |
| A task exists but is unpublished, unsuccessful, or has incomplete coverage | Record environment, state, and gaps. Recommend that the DataOps owner verify publication, execution, and historical coverage. This skill does not publish, run, or backfill it |
| No supporting table exists, or fields, grain, historical data, or today's data are missing | Record affected assets and required tables, fields, grain, definitions, ranges, and freshness for DataOps assessment. Pause configuration and migration for those assets. Do not invent IDs or claim completion |
| Catalog permission is insufficient or production relationships are unverified | State known facts and unknowns. Recommend verification by an authorized owner; do not expand authorization or switch identities |

Use precise report statuses such as no related task found, processed-data gap, or production method unconfirmed. Do not fall back to raw detail queries or SQL merely because a task is missing; SQL cannot fix missing data or definitions in the processed table. Do not automatically generate tasks, Workflows, or backfill scripts. Handle an explicit later development request as a separate task.
