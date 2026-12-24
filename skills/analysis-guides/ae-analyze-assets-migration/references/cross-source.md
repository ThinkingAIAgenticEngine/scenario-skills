# Model Mapping Configuration Execution Contract

Verify the following interfaces with search/inspect in each target environment. Company-level visibility does not prove project permission.

```sh
ae-cli --host <host> capability search cross_source_config --domain metadata --project-id <真实项目ID>
ae-cli --host <host> capability inspect metadata.cross_source_config.upload --project-id <真实项目ID>
```

Verified interfaces are `metadata.cross_source_config.list`, `upload`, `check`, and `check_status`. The public workflow supports Excel batch import and validation, not individual CRUD, template export, source preview, or enum management. Do not configure individual entries through the browser. Report a blocker if the CLI is unavailable. An empty search result alone does not prove absent deployment or permission. Inspect the exact interfaces documented here rather than guessing IDs. If inspect also fails or the upload purpose is absent, report that evidence.

Before generation, follow [Production Table Authorization](table-authorization.md) to verify source-table visibility in the analysis project. Authorization does not replace configuration validation.

In `prepare` mode, execute discovery/inspect/list only; do not perform the upload, import, or check operations below. Never submit an import merely to test the template. Only a real import parses and persists the workbook; dry-run cannot establish Excel compatibility.

1. Generate a new XLS/XLSX from the project template or packaged blank template, preserving the original. Follow actual headers and validation prompts to populate the main configuration, properties, event names, and event-property mappings. Do not fabricate entries on unused tag/entity/dimension sheets. Use verified technical Datasource names, production database tables, entities, date partitions, time zones, and types. A DataOps repo name is not an analysis-side Datasource name. List added/replaced route_code values and check cross-sheet references and output-name conflicts. If template compatibility, configuration-detail syntax, or mappings are unknown, generate a local draft only; do not describe it as ready to import.
2. After inspect, verify `cross_source_config.workbook` through `analysis input-file purpose list`. Upload with `analysis input-file upload` and retain the input_file_id bound to user, project, and purpose.
3. `metadata.cross_source_config.upload` accepts project_id, input_file_id, and optional lang=zh. It adds routes and updates existing configurations with the same route_code; configurations absent from the file are not deleted. It is high-risk-write. Follow the ae-capability final dry-run and user-confirmation workflow. Recheck authorization scope if the file or target changes.
4. Import status=success means parsing and persistence completed only. Inspect requires_review and business failure details. List configurations to resolve actual IDs.
5. Submit check with project and actual configuration ids; query check_status using the same IDs. Do not resubmit while checking. Use bounded polling and report unfinished work honestly.
6. Report validation success only when completed=true and successful=true. On failure, inspect msg_map and retain the returned page_url.

Gateway validate/dry-run does not parse Excel, import configurations, or execute configuration validation. After an import timeout, list and inspect the page before retrying. Do not bypass the capability boundary through unpublished page APIs or direct database writes.

## Exact Excel Format and Generation Checks

Use `assets/cross-source-template.xlsx` or the target project's template. Instructions may be in `xl/drawings/*.xml` text boxes; reading cells or validation prompts alone is insufficient. In the packaged template, the Datasource selection value is a complete technical table name, `catalog.schema.table`, not a display name or DataOps repo name. Follow the actual template for other versions.

The main configuration, event-property details, event-name details, and event-property mapping sheets must reference matching route_code, output event names, and output property names. Leave unused tag/entity/dimension sheets blank. Leave download-only columns such as status and original type blank as instructed.

Write configuration details as one `key:value` per line, using an ASCII colon without extra spaces. Enum values must match the template exactly. The technical enum `自定义SQL` must not become `自定义 SQL`. Check other literals such as `固定值`, `单列日期分区`, `宽表`, and `事件表` just as strictly. The following is a format example for a user-day table with a string business date. Replace fields, time zone, and expression based on project evidence:

```text
主体列:user_id
数据分区方式:单列日期分区
日期信息列:bd
日期信息格式:yyyy-MM-dd
事件名取值方式:固定值
事件名称:<拟新增且无冲突的事件名>
事件时间取值方式:自定义SQL
事件时间逻辑:try_cast(bd || ' 00:00:00' as timestamp)
事件时区取值方式:固定值
事件时区:<已核实的时区值或模式>
```

In this template version, the enum-logic field can contain `更新方式:手动上传`. Do not fabricate enum rows when none are needed. 99 means local-time mode, not UTC+99, and is not a cross-project default.

Preserve the original template and generate a new file. For templates with drawings or validation extensions, prefer targeted ZIP/XML edits that retain other parts. Avoid losing extensions through a general-purpose library save. Read back every populated cell and verify consistent references, required fields, name conflicts, and unchanged sheets/instructions/validation structures. Record a file hash. Neither local checks nor gateway dry-run prove that business import will succeed.

## Recovery from Import and Validation Failures

- On parsing failure, inspect meta.business_result.result.fail and check the actual cell, key, separator, and enum at the reported row. Tests succeeded after correcting both enum-internal spaces and separator spaces; do not claim the parser's behavior for each kind of whitespace was independently established.
- List first to determine whether anything was partially persisted. Corrections limited to serialization of already authorized content may continue within the original business scope. Recheck authorization for changes to source tables, targets, output assets, or replacement scope. Regenerate, verify the hash, and upload again; use the new input_file_id, not the old one.
- If import succeeds but validation cannot find the Datasource, first read back the PRODUCT table and columns, then check project authorization. After authorization is fixed, revalidate the same configuration ID only.
- If submission or response times out and write status is unknown, query the same route_code before retrying. Do not resubmit validation while checking.
