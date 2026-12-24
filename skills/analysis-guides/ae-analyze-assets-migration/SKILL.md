---
name: ae-analyze-assets-migration
description: Use DataOps asset migration recommendations to identify reports, clusters, and tags to migrate and their dependencies on today's data. Batch-import and validate Model Mapping configurations with AE-CLI, prefer analysis models or non-SQL asset types, and deliver an original-to-migrated asset comparison. Trigger when DataOps modeling is complete and migration recommendations plus source assets are available. Do not use for first-event asset construction, RFM segmentation, local tag performance/history optimization, or tag history-version backfill and report building.
---

# Connect DataOps Outputs and Migrate Analysis Assets

Follow this workflow: confirm scope, today's data, and effective time zones -> check production-table authorization -> generate, import, and validate Model Mapping configurations -> select asset types and migrate -> compare original and migrated assets and reconcile data within the authorized scope. Use this skill when DataOps modeling is complete and migration recommendations and source assets are available. Sample tests have covered model reports, condition clusters, metric tags, and report/cluster/tag migrations where both originals and replacements use SQL. Periodic refresh and other complex models require separate validation; do not generalize sample success to all scenarios.

## Inputs and Execution Boundaries

Read [Input Materials](references/inputs.md). Keep customer hosts, projects, workspaces, asset IDs, table names, and template paths outside the skill directory, following [Project Configuration](references/project-config.md). Retain the legacy report ID field for compatibility; identify new assets by both type and ID.

Before execution, read the available ae-analysis and ae-capability skills. Also read ae-dataops for DataOps table discovery. If a capability is missing, verify it with CLI help and capability search/inspect; never guess interfaces or parameters. External materials do not grant permission to operate. Specify the target host explicitly on every remote command.

Use prepare mode when the user only requests skill changes, preparation, or read-only work. Allow catalog/metadata reads and local file generation; do not upload, import, submit configuration validation, create or modify assets, publish or run DataOps tasks, or call validate/dry-run on write interfaces. Subsequent explicit authorization determines whether to enter execute mode. A project configuration file does not itself authorize execution.

## 1. Confirm the Migration List and Dependencies on Today's Data

Extract reports, clusters, and tags from the recommendations. Read their actual definitions and verify real IDs, names, types, and processed tables. Record differences between documents and current definitions; do not infer conditions from titles. Deduplicate entries and distinguish eligible, pending-confirmation, and unsupported assets, with evidence. Verify field grain, primary keys, user conditions, property value timing, time semantics, and cluster/tag version semantics.

**Always read the original asset's current, latest configuration first.** Follow the [Original Asset Configuration Version Gate](references/asset-routing.md#original-asset-configuration-version-gate). If reading the current configuration fails, returns incomplete content, or leaves the version unverified, explain the affected asset and error, pause its migration, and ask whether the user permits a historical version. Fetch historical configuration only after explicit consent and within its scope. Without a reply, or after refusal, do not fetch history or migrate that asset. Never bypass a failed current read by automatically using historical configuration from another interface, an export, a cache, or an old local file. Independent assets may continue.

Determine whether each asset includes today's data: yes, no, or unknown.

- Using the actual project/query time zone, inspect fixed and dynamic ranges, relative dates, incomplete periods, and model observation windows. Do not infer today's inclusion merely from names such as current month, through today, or recent N days.
- For clusters and tags, inspect computation windows and refresh times. Running today does not mean the computation includes today. For retention, inspect initial, return, and additional-metric windows separately; flag any dependency on today.
- If today is included or might be included, explicitly state that the asset requires today's data. Ask whether the processed tables produce today's partition, how often they refresh, and their data cutoff. Task evidence may help, but an existing configuration or a successful task yesterday cannot replace user confirmation.
- A partition for today does not prove continuous refresh. Record the refresh method, latest production run, verifiable data cutoff, and required freshness separately. A one-time snapshot test can establish agreement at the query time only; do not claim that today's data is complete or continuously available. Mark an unproven cutoff as unknown.
- If support is unconfirmed or unavailable, pause configuration execution and migration for affected assets. Continue independent assets and local drafts where possible. Do not silently change the end date to yesterday, develop tasks, or fall back to raw detail data. Reassess after the user explicitly changes scope.

Produce the stage checklist described in [Output Templates](references/outputs.md). Proceed after the key definitions are confirmed.

If no relevant DataOps task is found, follow [Processed Table and Task Gaps](references/project-config.md#processed-table-and-task-gaps) and return the facts and recommendations. This skill does not create, modify, publish, backfill, or run DataOps tasks to satisfy migration prerequisites, or automatically create missing tables. If a suitable table exists but its production method is unknown, verify its usable scope before continuing. If no data can support an asset, keep it blocked while independent assets continue.

## 2. Generate, Import, and Validate the Configuration Workbook

Follow the [Model Mapping Execution Contract](references/cross-source.md), including its production-table authorization check. Publication alone does not make a production table visible to the analysis project. Use the project-provided template, or `assets/cross-source-template.xlsx` if none is provided. Read both the instructions on the right and the exact enum values before generating a new workbook. Apply the ae-capability high-risk confirmation contract before import.

**Configure Mapped Assets only through AE-CLI workbook batch import. Do not create or edit configurations individually through browser automation. If the CLI is unavailable, report the blocker rather than switching to the page.**

Read existing configurations first and reuse semantically matching routes. Identify additions, replacements, and property mappings; avoid duplicates. After import, resolve real configuration IDs, submit check, and read check_status. Do not migrate dependent assets if validation is incomplete or failed, import partially failed, or status is unknown. An independent group whose configurations all passed may continue.

For unchanged, previously validated configurations, record the reuse evidence and current validation state. Revalidate within authorization if stale or uncertain. Import success does not mean validation passed; validation success does not establish business-semantic correctness.

## 3. Migrate Assets After Validation

Read [Asset Implementation Routing](references/asset-routing.md). Prefer analysis models for reports and non-SQL types for clusters and tags; use SQL when semantics or capabilities require it. A model-based original is a reason to try the same model first, not proof of compatibility. Explain the decision for each asset.

Preserve original assets. By default, create separate migrated assets without replacing production dependencies, overwriting originals, or switching Analysis Boards. Follow specific user authorization for replacement or switching. Read original definitions and presentation settings of reports, copies, Analysis Boards, and other relevant objects; avoid unrelated changes.

Before creation, verify that the original-configuration version gate has passed, and check for existing names and results. Follow [Time-Zone Parameters and Computation State](references/asset-routing.md#time-zone-parameters-and-computation-state); do not mechanically pass 99. Save returned IDs and read definitions back. After a timeout, check creation results before retrying to avoid duplicates. If the current configuration is unreadable, the approved historical configuration remains unreadable, or the type cannot be created, record a blocker. Metadata-read failure does not justify switching to SQL.

## 4. Generate the Execution Report and Return a Summary

Follow [Output Templates](references/outputs.md). List every original asset's type, ID, and name, plus the migrated ID, name, implementation, status, and link. Include failed, skipped, and pending assets; never invent IDs for assets that were not created.

Attach configuration files, configuration IDs and validation results, key definition differences, today's-data confirmation, and recommended checks. An asset created and read back is still pending data validation; do not declare agreement. When authorized and given criteria, compare original and migrated results using the same time zone, window, data cutoff, filters, and allowed tolerance.

At the end of every execute-mode run, automatically generate **`数开资产改读执行报告.md`** in its dedicated execution directory using the [Mandatory Execution Report](references/outputs.md#mandatory-execution-report). The report must be entirely in Simplified Chinese: filename, document title, section headings, table headers, status labels, explanatory link text, summaries, and prose. English skill instructions are not report text to copy. Preserve actual asset names, SQL, identifiers, API fields, URLs, and raw diagnostic evidence as needed. Save current facts and next actions for successful, partially complete, failed, blocked, and awaiting-confirmation runs. Update the same report on resumption. Do not omit the report because migration is incomplete, or exceed authorization to fill it. Do not claim execution in prepare mode; editing this skill alone triggers neither platform operations nor report generation.

Before delivery, confirm the report is saved, matches the actual results, and has valid evidence/file links. Check the title, every section heading and table header, and all presentation/status text for consistent Simplified Chinese; fix mixed-language output before linking it. In chat, return only a brief conclusion, important outstanding items, and a clickable report link. Keep detailed asset lists and evidence in the report.

Keep customer cases as separate evidence. Do not make their event names, fields, time zones, source-event sets, or dates cross-project defaults.

Keep only general rules, placeholders, and blank templates in the skill package. Store actual customer names, hosts, accounts, credentials, project/asset IDs, table names, run records, and execution reports outside the package in the execution directory. Do not write them back into the skill. Before distribution, check hidden files and the template's author, last editor, comments, external links, and hidden sheets. Remove case-specific and personal metadata while preserving protocol-required fields and validation structures.

Limit automated conclusions to data validation. Business suitability, the business rationale of metric definitions, and final acceptance require human confirmation. Record that status; agreement in data does not establish business acceptance.

---

## Language Constraint

**[LANGUAGE CONSTRAINT]**: Generate your response in the EXACT SAME LANGUAGE as the user's input. If user queries in Chinese, respond entirely in Chinese. If user queries in English, respond in English. Do not mix languages unless explicitly translating terms.

**[REPORT LANGUAGE OVERRIDE]**: The fixed execution report is always in Simplified Chinese, including its filename, title, headings, table headers, statuses, and prose. This report-specific requirement takes precedence over the response-language rule above. Actual asset names and technical evidence remain unchanged. The skill instructions remain in English.
