# Authorize Production Tables for an Analysis Project

Check before configuration import and when validation reports `DATA_SOURCE_ERROR_NO_DATA_SOURCE` (Datasource not found; check whether it has been authorized). First read ae-dataops and its `references/dataops-resource-group-auth.md`, and verify the installed command's `--help`. These commands belong to `dataops_repo`, not the metadata gateway. An absent authorization interface in the Model Mapping catalog does not mean the CLI lacks authorization support.

## Discovery and Scope Selection

Append `--host <目标host>` to every command. Use the confirmed workspace, production table, and project ID:

```sh
ae-cli dataops_repo +list_auth_tables --spaceCode <space> --schemaType PRODUCT --keyword <table> --host <host>
ae-cli dataops_repo +list_auth_subjects --spaceCode <space> --host <host>
ae-cli dataops_repo +list_resource_groups --spaceCode <space> --host <host>
ae-cli dataops_repo +get_resource_group --spaceCode <space> --resourceCode <真实资源组code> --host <host>
```

Confirm that the table is in PRODUCT, the target project is an eligible subject, and existing authorization is ACTIVE. DEV tables cannot be authorized directly. Publication is a separate operation requiring its own authorization.

- If the user explicitly requests the built-in production-tables resource group, use the discovered `<space>_product_all`. Explain that it covers all current and future matching production tables in that workspace, not just one table.
- If the user names a specific table, default to a custom IN resource group with an explicit table list and look for a reusable group first. If a new group is needed, use `+create_resource_group --spaceCode <space> --resourceName <新组名> --schemaType PRODUCT --tables <table> --host <host>`, save the actual returned resourceCode, and inspect missingTables. Do not automatically broaden to a whole database, workspace, or all projects.
- In read-only prepare mode, record gaps only. In execute mode, operate within user authorization. If sharing must expand beyond that authorization, present the exact resource group, tables, and project for confirmation first.

## Execution and Verification

```sh
ae-cli dataops_repo +grant_resource_group --spaceCode <space> --resourceCode <真实资源组code> --projectIds <项目ID> --host <host>
ae-cli dataops_repo +get_resource_group --spaceCode <space> --resourceCode <真实资源组code> --host <host>
```

grant is incremental and preserves other subjects in the group. It may also re-enable disabled authorization, so read the scope before executing. It requires the workspace's dwDataAuthEdit permission. Treat authorization as effective only after the target project's readback shows `status=ACTIVE`. Reuse an already ACTIVE, matching scope without writing again.

After authorization, resubmit `check` for existing configuration IDs, then read `check_status`; do not reimport or recreate routes. Continue only when `completed=true` and `successful=true`. If validation still fails, inspect the original msg_map, real database table name, and fields. Do not attribute every failure to authorization or bypass validation to create downstream assets. If permission is missing, report the required permission and exact target without changing identities.
