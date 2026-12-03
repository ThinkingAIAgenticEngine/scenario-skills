# Setup, commands and access recovery

Use the organization's configured AE host and the installed CLI's help. This guide targets AE 6.0 and 6.1. Command availability depends on the host, CLI version, project features and account permissions.

## Local environment

From the skill directory, run `python3 scripts/check_environment.py`. It locates an executable on PATH or in the user's local bin directory. It emits JSON and does not start the CLI. A successful check leaves account, query and write access to be verified separately. For setup, see the [official installation guide](https://github.com/ThinkingAIAgenticEngine/ae-cli/blob/main/cli-installation-guide.md). Where available, WorkBuddy's ThinkingAI AgenticEngine connector can supply the binary.

Use Node.js 20 or later for the CLI installation. Run setup and sign-in interactively if needed. Replace the example host with the organization's AE address.

```sh
npx @thinkingai/ae-cli@latest install
ae-cli auth login --host "$AE_HOST"
ae-cli update --host "$AE_HOST"
```

An interactive terminal can run `ae-cli --version`. Noninteractive version checks may hang or trigger an update. Use the CLI's own credential store. The skill needs no credentials in chat or output. Use `ae-cli auth logout` to end the CLI session. For update failures, check connectivity and registry access before retrying.

## Discover and operate

The examples use shell variables containing confirmed inputs. For an existing tag, SOURCE_TAG_NAMES_JSON is a one-element JSON array containing the exact source tag name. TABLE_REF is the quoted SQL reference returned by discovery. INIT_DEFINITION_JSON and DAILY_DEFINITION_JSON contain the initialization and daily SQL tag definitions, including any date parameters. Observe the host's supported flags with `--help`.

```sh
ae-cli analysis user-tag get --project-id "$PROJECT_ID" --tag-names "$SOURCE_TAG_NAMES_JSON" --include-history-dates true
ae-cli analysis query-cluster list --project-id "$PROJECT_ID"
ae-cli project timezone get --project-id "$PROJECT_ID"
ae-cli analysis sql-table list --project-id "$PROJECT_ID" --usage tag_cluster
ae-cli analysis sql-table columns --project-id "$PROJECT_ID" --table-ref "$TABLE_REF" --usage tag_cluster
```

For a migration, use `user-tag get` to read the entity, timezone, definition, history dates, last successful refresh, progress and schedule. Bind `TAG_TIME_MODE` from the original tag’s `cluster_zone_offset` or its explicit timezone inheritance setting. If inheritance is confirmed, resolve the effective project timezone. Preserve an event-local mode as a mode. If metadata is ambiguous, resolve it from the original tag settings before generating SQL. Read `cluster_refresh_zone_offset` separately for the schedule. For a new rule, resolve the subject and `ENTITY_ID` with `ae-cli project entity list --project-id "$PROJECT_ID"` and set `TAG_TIME_MODE` from the confirmed rule. Use the cluster permitted for this asset. For separate analysis queries, discover the table and columns with `--usage analysis` as well.

```sh
ae-cli analysis adhoc run --project-id "$PROJECT_ID" --model-type sql --definition "$CHECK_QUERY_JSON" --zone-offset "$TAG_TIME_MODE" --use-cache false
```

CHECK_QUERY_JSON contains the SQL and any supported parameters. Use the verified query timezone for timezone-dependent parameters. Compare returned results and retain the request ID when available.

Use the resolved entity and time mode to create the incremental tag. Set `NEW_TAG_NAMES_JSON` to a one-element JSON array containing `NEW_TAG`. Record the returned ID for subsequent writes and refreshes.

SQL tag `--definition-request` contract (do not pass raw backend DTOs or `selectType`; the server infers the value type from the second SQL column):

```json
// INIT_DEFINITION_JSON (uses built-in ${base_date:yyyy-MM-dd} macro; do not add base_date to params)
{
  "type": "sql",
  "sql": "WITH source_events AS (...) SELECT user_id, ... FROM source_events WHERE business_time >= TIMESTAMP '2026-11-01 00:00:00' AND business_time < TIMESTAMP '${base_date:yyyy-MM-dd} 00:00:00' GROUP BY user_id"
}

// DAILY_DEFINITION_JSON (binds yesterday's history snapshot and single-day events via PartDate)
{
  "type": "sql",
  "sql": "WITH previous AS (... WHERE cluster_name = '<new_tag_name>' AND ${PartDate:date1}) ...",
  "params": [
    {
      "name": "date1",
      "type": "part_date",
      "recent_day": "1-1"
    }
  ]
}
```

```sh
ae-cli analysis user-tag create --project-id "$PROJECT_ID" --tag-name "$NEW_TAG" --display-name "$DISPLAY_NAME" --entity-id "$ENTITY_ID" --zone-offset "$TAG_TIME_MODE" --definition-request "$INIT_DEFINITION_JSON"
ae-cli analysis user-tag get --project-id "$PROJECT_ID" --tag-names "$NEW_TAG_NAMES_JSON"
```

Poll the create-triggered calculation until `progress=100` and `refresh_time` is present. Verify the new tag’s effective calculation timezone (`cluster_zone_offset`), refresh timezone (`cluster_refresh_zone_offset`), entity (`entity_id`), inferred value type (`select_type`), and `users_num` against the resolved contract and expected baseline.

Backfill the required dated baseline snapshot(s) in `history_tag_<project_id>` before switching to the daily definition. Passing `--refresh-date YYYY-MM-DD` expands `${base_date:yyyy-MM-dd}` to that run date and writes `"$tag_date" = YYYYMMDD` (covering business days through `YYYY-MM-DD` minus 1 day). Confirm the mapping on the target host. Poll the historical inventory until the exact `tag_date` has `history_tag_status="normal"`:

```sh
ae-cli analysis history-tag refresh --project-id "$PROJECT_ID" --tag-name "$NEW_TAG" --refresh-date "$BASELINE_RUN_DATE"
ae-cli analysis history-tag list --project-id "$PROJECT_ID" --tag-name "$NEW_TAG"
```

Verify the cutoff against the history rows for the exact `"$tag_date"` version key. Before applying the daily definition, verify the dated baseline that its first calculation will read.

```sh
ae-cli analysis user-tag update --project-id "$PROJECT_ID" --tag-name "$NEW_TAG" --definition-request "$DAILY_DEFINITION_JSON"
ae-cli analysis user-tag get --project-id "$PROJECT_ID" --tag-names "$NEW_TAG_NAMES_JSON"
```

Read `computation.status` (`submitted` | `running` | `succeeded` | `failed` | `not_triggered`), `result_freshness.status` (`stale` | `fresh`), `next_action` (`poll_get` | `none`), `refresh_time`, and `definition_request.params`. When the write starts a computation (`next_action=poll_get`), poll `analysis user-tag get` until `computation.status=succeeded` and `refresh_time` advances. A second refresh at this stage would duplicate the work. If no computation started and a fresh result or retry test is required, explicitly refresh the intended tag, then poll. For a same-day replay, confirm that the relative parameter still selects the original business date. Use a dated history refresh when the intended date differs. On error, re-read the tag before retrying.

```sh
ae-cli analysis user-tag refresh --project-id "$PROJECT_ID" --tag-name "$NEW_TAG"
ae-cli analysis-meta asset url-get --project-id "$PROJECT_ID" --resource-type tag --resource-id "$NEW_TAG_ID"
```

## Dated history refresh

Start from a verified checkpoint and process each missing business day D in order. Confirm that history version D covers through D−1. Use the relative daily definition for a dated refresh only after verifying that the host resolves it to D when the requested history version date is D+1.

Otherwise use a dated copy of the daily definition with `params: [{"name":"date1","type":"part_date","start_time":"<D>","end_time":"<D>"}]` and the same SQL, replacing both dates with D in `YYYY-MM-DD` format. Use this copy before consumer cutover or within an authorized recovery that allows temporary current-result changes. Pause an active schedule and let in-flight runs finish before changing the definition. Poll the update-triggered computation and read back the fixed dates before submitting the history refresh.

For each D, reuse a completed version D+1 if its saved values reconcile through D. Otherwise submit `history-tag refresh --refresh-date "$RUN_DATE"` with the same project and tag flags as above, where `RUN_DATE` is D+1. Wait for that exact version to become `normal` and reconcile its saved values through D before advancing. Before restoring the relative definition after dated updates, verify the predecessor for its immediate calculation, then poll and reconcile the current result. Recheck the next run's predecessor before resuming the schedule. For manual refresh, materialize and verify the dated output needed by the next run as well.

## Daily automatic refresh

Use the agreed time in the verified scheduler timezone. Resolve the first scheduled run’s effective computation date R and verify that its input version R−1 covers through R−2. A November 21 trial that calculates November 20 needs a verified November 21 version before a November 22 scheduled run. Apply the dated history refresh above if the required version is missing. This example sets 04:00 and enables backups in the same update.

```sh
ae-cli analysis user-tag update --project-id "$PROJECT_ID" --tag-name "$NEW_TAG" --auto-refresh-schedule '{"frequency":"daily","time":"04:00"}' --enable-history-tag-backup true
ae-cli analysis user-tag get --project-id "$PROJECT_ID" --tag-names "$NEW_TAG_NAMES_JSON"
```

On the returned tag, verify `enable_auto_refresh=1`, `enable_history_tag_backup=1`, `scheduler_ui_config.schedule_type=DAY`, the agreed `hours` and `minutes`, and `cluster_refresh_zone_offset`. Report the confirmed schedule. After the first scheduled run, verify its completion, advanced refresh time and saved result for the expected business day, then confirm its dated history version is `normal` and matches that cutoff.

## Access and degraded operation

| Available evidence | Deliverable | Evidence status |
|---|---|---|
| CLI and project read access | Discover metadata and compare results. Apply only authorized writes when write access is available. | Record actual reads, writes and refresh results separately. |
| Known metadata, unavailable query access | Prepare complete SQL if identifiers, types, time semantics and baseline are established. Provide manual verification steps. | Mark unexecuted checks and user-confirmed facts. |
| Missing metadata or unverifiable prior state | Provide a design and request the smallest missing input or a tested alternative state store. | Leave deployment pending. |
| Governance unavailable | Verify the tag independently. Request a dependency inventory before redirecting consumers or retiring the old source. | Report downstream impact as unknown. |
