# Input Materials

| Material | Minimum content | How to obtain it |
| --- | --- | --- |
| Target environment and project | host, project link or ID, workspace | Reuse user context and verify read-only |
| Asset migration recommendations | Reports/clusters/tags in scope, target processed tables, and caveats | Documents, checklists, or user instructions |
| Source assets | Types, IDs, names, and actual computation definitions | Prefer CLI reads; do not make the user reorganize available information |
| Processed tables and definitions | Datasource, database tables, fields, primary-key grain, time zone, source-event set, null handling, and historical coverage | Metadata, processing SQL, or DataOps documentation |
| Today's-data support | Whether today is produced, refresh frequency, and cutoff | Ask for confirmation for assets that include or might include today |
| Model Mapping template | Applicable XLS/XLSX | Prefer the project-provided template; otherwise read assets/cross-source-template.xlsx |
| Authorized scope | prepare/execute, new asset naming, and permitted actions | Follow the current user request and existing read-only constraints |

The package contains a blank configuration template with personal document properties removed. It retains sheets, instructions, and validation structures, but must not be described as the latest template for every environment. Read actual headers, validation prompts, and mapping requirements before generation, and verify target-version compatibility. If compatibility or the configuration-detail contract is unknown, prepare a draft only; do not guess fields and import it.

Ask only for gaps needed at the current stage, rather than requesting all materials at once. Read accessible asset definitions directly. Evaluate models and non-SQL cluster/tag types first; do not require the user to preselect SQL. For later data reconciliation, confirm representative dates, filters, a common cutoff, and allowed tolerance.
