# Implementation Routing for Reports, Clusters, and Tags

## Shared Behavior

Read actual definitions, target processed tables, and Model Mapping configurations. Map each original event/property/aggregation/filter to processed-table fields, Mapped Assets, and the target model or asset type. Create assets only after dependent configurations pass validation and today's-data prerequisites are satisfied.

Preserve the Analysis Subject, deduplication grain, time windows, filter logic, current User Properties versus event-time properties, and cluster/tag historical-version policies. Processed-table snapshot properties do not automatically replace current User Properties. SQL cannot compensate for missing dimensions, dates, or definitions in a processed table.

## Original Asset Configuration Version Gate

Apply this gate to every report, cluster, and tag to migrate, including model, rule, and SQL types. A configuration version is a version of the asset definition itself. Cluster/tag result dates, data snapshots, and historical computation results are not configuration versions and cannot replace them.

1. Read the latest configuration through the asset's current-definition interface. Verify identity, completeness, and the interface's current-version semantics. Retain the returned version/update time. If no version number is returned, say so and use the verified interface contract to explain that this is the current definition; do not invent a number. Do not assume the first entry in a history list or the most recent historical record is the current configuration.
2. If the current read fails, including an unavailable definition, partial result, or unverified current version, preserve the original error, asset type/ID/name, and impact. Immediately pause that asset's migration and ask whether historical configuration is permitted. Until explicit consent arrives, do not call historical-configuration interfaces, export historical definitions, or substitute cached content, test files, old reports, or historical results from another interface.
3. Explain specifically that the current configuration could not be read, a historical version may differ from the current definition, and ask whether migration based on history is allowed. This consent applies only to the listed assets and configuration baseline. General authorization to continue testing or migration does not approve historical fallback.
4. Read history only after consent. If a version is specified, use only that version. If history is permitted but no version is selected, list genuine version metadata, such as number and time, and ask the user to select. If the user explicitly permits the most recent available historical version, select within that scope and record the basis. Fetch the selected configuration without mixing fields from multiple versions.
5. After refusal, mark the asset as skipped because the current read failed and historical fallback was not authorized. Without a reply, mark it as awaiting confirmation to use history. Neither state permits dependent configuration import, asset creation, or migration. Other batch assets with confirmed definitions and no dependency conflicts may continue.
6. If the approved historical configuration is still unreadable or incomplete, report the actual error and keep the asset blocked; do not automatically try earlier versions. After historical migration, explicitly label the baseline as historical and record consent, version, and time. Never present execution of the current original asset as execution of that historical baseline. If the matching historical baseline cannot be executed, state that historical-baseline data validation is incomplete; do not claim equivalence to the latest current asset.

Read failure does not justify a switch to SQL. Historical fallback consent does not authorize overwriting current assets, rolling back originals, or switching production dependencies.

## Reports

Record each original asset's actual type. For an original SQL asset, inspect multi-stage aggregation, window ranking, joins, and output semantics before deciding whether a model can express it equivalently. If not, retain SQL and replace only the data layer proven to be supported by the processed table. Do not simplify a complex original SQL definition into a different business definition.

1. For a model-based original report, evaluate the same model first. For an original SQL report, a model path may also be evaluated.
2. Check whether the model expresses the target events, properties, aggregations, per-metric filters, formulas, groups, time settings, and additional metrics. Compare complete configurations, including period completion and presentation; do not merely change an event name.
3. Typical rules: one daily-table row is not one original event; count people by the correct entity with appropriate activity conditions; event counts may require SUM of a count field; deduplicate full-month users across the full window rather than summing daily users; calculate ratios from their numerator and denominator. For retention, map initial, return, and additional metrics separately and retain observation windows. For distribution, retain per-user aggregation, rounding, finite-value filters, and bucket boundaries.
4. Use an analysis model when it preserves semantics. Otherwise explain the specific limitation and create a SQL report reading the processed table directly. Do not skip model evaluation just because SQL is easier to generate.
5. Discover commands using the current ae-analysis report/model references and inspect. Do not write back an entire report get response containing internal read-only helper fields. Never flatten historical nested filters without authorization.

## Clusters

Read the original cluster definition and refresh method first. Evaluate non-SQL event-behavior, property-condition, combination, or other types supported by the current CLI. These are candidate categories, not fixed API enums. Conditions on Mapped Events must preserve the statistical window and qualifying member set.

Use a matching non-SQL type if it preserves semantics. Otherwise record the capability or semantic limitation and use a supported SQL Cluster. Return the set of subject IDs required by the platform contract; a count is not a member list. Discover and read the ae-analysis cluster-creation and definition-model references, using actual supported types and schemas.

## Tags

Confirm the tag's entity, value type, multiple-value handling, null/no-behavior-user semantics, historical versions, computation window, and refresh schedule. Evaluate supported metric, condition, first/last, or other non-SQL types; do not treat all tags as event-count tags.

Use the applicable non-SQL type when it preserves semantics. Otherwise explain why and use a SQL Tag. SQL must meet the entity/value-column contract at the correct grain without duplicate-entity conflicts. Creation, enabling refresh, and actual computation are separate actions; follow authorization for each and do not claim computed values merely because creation succeeded.

## Status and Failures

For each asset, record preferred-type evaluation, selection rationale, required Mapped Asset IDs, creation result, definition readback, and data-validation state. Report actual interface or permission failures and retain drafts. Do not bypass limitations through browser automation or unpublished interfaces.

## Time-Zone Parameters and Computation State

Record the original asset time zone, Mapped Event time zone, project default, and effective query time zone separately. Different interfaces do not necessarily accept the same parameters.

- Model queries can use `--zone-offset 99` for local-time mode. The Model Mapping template can also use 99 when this meaning has been verified.
- Tests found that cluster/tag create with an explicit 99 returns `ZONE_OFFSET_INVALID`. Do not mechanically copy 99 from the original asset into creation parameters. First verify that omitting it will use a project default with the same semantics. If verified, omit it and read back `cluster_zone_offset`, the tag's `cluster_refresh_zone_offset` where relevant, entity, and window after creation. Proceed to result acceptance only when actual readback agrees.
- Use a project-supported value for a fixed UTC offset. If the default differs or cannot be verified, pause affected assets and report the exact interface error and original/target time zones. Do not substitute 8, drop the time-zone requirement, or switch to SQL to bypass the problem.
- Get an existing tag by its exact name individually. An absent item in batch get can fail the whole batch with `USER_TAG_NOT_FOUND`; this does not prove the original tag is absent.
- Cluster/tag create automatically starts initial computation; do not issue an extra refresh. Follow the returned next_input, confirm successful computation, progress=100, and refresh time/freshness before exporting members. Record initial computation, periodic refresh, and historical backup separately. Do not enable periodic refresh unless requested.

## Data Reconciliation Within the Authorized Scope

When testing a requirement that cannot be directly expressed by models/rules and therefore needs SQL, include genuinely created or existing original SQL reports, SQL Clusters, and SQL Tags. Explain the missing expression capability in the current public model/rule contract. Preserve original and migrated SQL and verify their types and complete calculation logic. Rewriting a simple model or rule as SQL proves SQL creation only; it does not substitute for this scenario. Do not infer that every possible platform composition is unsupported merely from a limitation in one interface.

When the user requests a completed test, continue from creation/readback to data validation. Do not broaden a request for creation or a comparison list into a full test. Use the same project, time zone, window, filters, and cutoff. Respect a source snapshot's valid range; do not test future dynamic dates against an expired snapshot.

Batch reports only when the same parameters apply to each report. When overriding dates or filters, query SQL and non-SQL reports separately. For SQL reports, pass only saved parameter names through `--sql-params`. Check `meta.warnings[]` for `OVERRIDE_IGNORED_FOR_MODEL`. If a comparison parameter was ignored, rerun the affected reports with supported parameters and verify the effective scope before comparing results.

Use `analysis report-data run` only for bounded checks where each report succeeds with `has_more=false`. For full reconciliation, unknown result sizes or truncated previews, use `analysis report-data export --output <file>`. Wait for `status=SUCCEEDED` and `artifact_status=COMPLETED`, then verify that each requested report is present, complete and free of errors. Compare daily and full-window distinct counts and aggregates only for verified results.

For clusters and tags, use complete member export, report any ceiling, wait for SUCCEEDED / COMPLETED, and verify metadata row counts after download. Compare cluster member sets; compare both member sets and per-entity tag values, not merely counts or totals. Use the entity identifiers supplied by the export contract. If only Account ID/Distinct ID is returned, verify uniqueness and mapping scope; never treat a display name as User ID. Retain original files and machine-readable differences without exposing member details in the summary.
