#!/usr/bin/env python3
"""生成割裂检测、服务端缺失审计和 reg_time 定位 SQL。"""
import argparse
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

TABLE_REF = re.compile(r'^(?:"(?:[^"]|"")+"|[A-Za-z_][A-Za-z0-9_]*)(?:\.(?:"(?:[^"]|"")+"|[A-Za-z_][A-Za-z0-9_]*)){0,2}$')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sql_string(value):
    require(isinstance(value, str) and value != "", "SQL string values must not be empty")
    return "'" + value.replace("'", "''") + "'"


def identifier(value):
    require(isinstance(value, str) and value.strip() and "\x00" not in value, "invalid identifier")
    return '"' + value.replace('"', '""') + '"'


def table_reference(value):
    require(isinstance(value, str) and TABLE_REF.fullmatch(value), "table reference must be an exact sql-table discovery result")
    return value


def iso_date(value, field):
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value),
            f"{field} must use YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must use YYYY-MM-DD") from exc


def iso_timestamp(value, field):
    """All comparisons and SQL literals use the same discovered project clock."""
    require(isinstance(value, str) and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?", value
    ), f"{field} must be a project-local timestamp with seconds, without a zone suffix")
    return datetime.fromisoformat(value)


def timestamp_literal(value, field):
    return "TIMESTAMP " + sql_string(iso_timestamp(value, field).isoformat(sep=" ", timespec="microseconds"))


def validate_sources(data):
    skip = data.get("server_audit_skip", False)
    require(isinstance(skip, bool), "server_audit_skip must be boolean")
    require("server_lib_values" in data, "server_lib_values is required")
    for key in ("server_lib_values", "server_data_sources", "client_lib_values", "historical_server_lib_values"):
        values = data.get(key, [])
        require(isinstance(values, list) and all(isinstance(v, str) and v.strip() for v in values),
                f"{key} must be a list of non-empty strings")
        require(len(values) == len(set(values)), f"duplicate {key}")
    servers = set(data["server_lib_values"]) | set(data.get("historical_server_lib_values", []))
    require(servers.isdisjoint(data.get("client_lib_values", [])), "conflicting client/server library")
    if skip:
        require(not data["server_lib_values"] and not data.get("server_data_sources"),
                "skip requires a verified client-only window")
    else:
        require(data["server_lib_values"] or data.get("server_data_sources"),
                "confirm at least one server library or server data source, or verify a client-only window")


def server_sources(data):
    # These two ingestion channels may have no SDK name. Additional values need project confirmation.
    return sorted({"Restful_API", "Import_Tools", *data.get("server_data_sources", [])})


def validate_config(data):
    require(isinstance(data, dict), "config must be a JSON object")
    project = data.get("project_id")
    require(type(project) is int or (isinstance(project, str) and project.strip()), "project_id is required")
    start_value = data.get("start_date")
    end_value = data.get("end_date")
    if start_value is None and end_value is None:
        end = date.today()
        start = end - timedelta(days=2)
        data["start_date"] = start.isoformat()
        data["end_date"] = end.isoformat()
        data["time_range_source"] = "default_recent_3_days"
    else:
        require(start_value is not None and end_value is not None, "start_date and end_date must be provided together")
        start = iso_date(start_value, "start_date")
        end = iso_date(end_value, "end_date")
        data.setdefault("time_range_source", "user_confirmed")
    require(start <= end, "start_date must not be after end_date")
    check_mode = data.get("check_mode", "initial")
    require(check_mode in ("initial", "recheck"), "check_mode must be initial or recheck")
    if check_mode == "recheck":
        fix = iso_timestamp(data.get("fix_time"), "fix_time")
        require(fix.date() <= end, "recheck window ends before fix_time")
    table_reference(data.get("event_table"))
    table_reference(data.get("user_table"))
    validate_sources(data)
    for field in ("event_name_column", "event_time_column"):
        require(isinstance(data.get(field), str) and data[field], f"{field} is required")
    if data.get("device_id_column") is not None:
        require(isinstance(data["device_id_column"], str) and data["device_id_column"], "device_id_column must be a string or null")
    return data


def detection_sql(config):
    reg_time_filter = ""
    if config.get("check_mode") == "recheck":
        reg_time_filter = f'AND u1."#reg_time" > {timestamp_literal(config["fix_time"], "fix_time")}'
    replacements = {
        "EVENT_TABLE": table_reference(config["event_table"]),
        "USER_TABLE": table_reference(config["user_table"]),
        "EVENT_TIME_COLUMN": identifier(config["event_time_column"]),
        "START_DATE": sql_string(config["start_date"]),
        "END_DATE": sql_string(config["end_date"]),
        "REG_TIME_FILTER": reg_time_filter,
    }
    template_path = Path(__file__).resolve().parent.parent / "references" / "fragmentation-detection.sql"
    sql = template_path.read_text(encoding="utf-8")
    for key, value in replacements.items():
        sql = sql.replace("{{" + key + "}}", value)
    require("{{" not in sql and "}}" not in sql, "unresolved SQL template placeholder")
    return sql.rstrip()


def coverage_sql(config):
    require(config.get("check_mode") == "recheck", "coverage requires recheck mode")
    return f"""SELECT COUNT(*) AS post_fix_account_events
FROM {table_reference(config["event_table"])}
WHERE "$part_date" BETWEEN {sql_string(config["start_date"])} AND {sql_string(config["end_date"])}
  AND {identifier(config["event_time_column"])} > {timestamp_literal(config["fix_time"], "fix_time")}
  AND "#account_id" IS NOT NULL AND "#account_id" <> ''"""


def server_audit_sql(config):
    require(not config.get("server_audit_skip"), "server audit is skipped for this project (no server-side event data)")
    event = table_reference(config["event_table"])
    event_name = identifier(config["event_name_column"])
    event_time = identifier(config["event_time_column"])
    device = config.get("device_id_column")
    device_select = f"{identifier(device)} AS device_id" if device else "NULL AS device_id"
    device_group = f", {identifier(device)}" if device else ""
    sources = ", ".join(sql_string(value) for value in server_sources(config))
    clauses = [f'"#data_source" IN ({sources})']
    if config["server_lib_values"]:
        libs = ", ".join(sql_string(value) for value in config["server_lib_values"])
        clauses.append(f'"#lib" IN ({libs})')
    server_filter = " OR ".join(clauses)
    post_fix = ""
    if config.get("check_mode") == "recheck":
        post_fix = f'\n  AND {event_time} > {timestamp_literal(config["fix_time"], "fix_time")}'
    return f"""SELECT
    {event_name} AS event_name,
    \"#lib\" AS lib,
    \"#data_source\" AS data_source,
    {device_select},
    COUNT(*) AS missing_event_count,
    COUNT(DISTINCT \"#account_id\") AS affected_account_count,
    MIN(\"#account_id\") AS example_account_id,
    MIN({event_time}) AS first_missing_time,
    MAX({event_time}) AS last_missing_time
FROM {event}
WHERE \"$part_date\" BETWEEN {sql_string(config['start_date'])} AND {sql_string(config['end_date'])}
  AND ({server_filter}){post_fix}
  AND (\"#distinct_id\" IS NULL OR \"#distinct_id\" = '')
GROUP BY {event_name}, \"#lib\", \"#data_source\"{device_group}
ORDER BY missing_event_count DESC, event_name, device_id"""


def cause_sql(config, account_id, reg_time):
    require(isinstance(account_id, str) and account_id, "account_id is required")
    parsed = iso_timestamp(reg_time, "reg_time")
    event = table_reference(config["event_table"])
    event_name = identifier(config["event_name_column"])
    event_time = identifier(config["event_time_column"])
    device = config.get("device_id_column")
    device_select = f"{identifier(device)} AS device_id" if device else "NULL AS device_id"
    part_date = parsed.date().isoformat()
    return f"""SELECT
    {event_name} AS event_name,
    {event_time} AS event_time,
    \"#lib\" AS lib,
    \"#data_source\" AS data_source,
    {device_select},
    \"#account_id\" AS account_id,
    \"#distinct_id\" AS distinct_id,
    \"#user_id\" AS user_id
FROM {event}
WHERE \"$part_date\" = {sql_string(part_date)}
  AND \"#account_id\" = {sql_string(account_id)}
  AND {event_time} = {timestamp_literal(reg_time, "reg_time")}
ORDER BY {event_time}, {event_name}, \"#lib\""""


def load_pairs(path):
    """读取确认割裂组合 JSON：[{"account_id": ..., "distinct_id": ...}, ...]"""
    try:
        pairs = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read pairs file: {exc}") from exc
    require(isinstance(pairs, list) and pairs, "pairs must be a non-empty list")
    for pair in pairs:
        require(isinstance(pair, dict), "invalid pair entry")
        require(isinstance(pair.get("account_id"), str) and pair["account_id"], "pair.account_id is required")
        require(isinstance(pair.get("distinct_id"), str) and pair["distinct_id"], "pair.distinct_id is required")
    return pairs


def pair_timing_sql(config, pairs):
    """窗口内的事件时间顺序，不代表入库顺序。"""
    event = table_reference(config["event_table"])
    event_time = identifier(config["event_time_column"])
    accounts = sorted({pair["account_id"] for pair in pairs})
    distincts = sorted({pair["distinct_id"] for pair in pairs})
    acc_in = ", ".join(sql_string(v) for v in accounts)
    dis_in = ", ".join(sql_string(v) for v in distincts)
    start = sql_string(config["start_date"])
    end = sql_string(config["end_date"])
    return f"""SELECT 'did_solo' AS metric, NULL AS account_id, \"#distinct_id\" AS distinct_id, MIN({event_time}) AS first_time
FROM {event}
WHERE \"$part_date\" BETWEEN {start} AND {end}
  AND \"#distinct_id\" IN ({dis_in})
  AND (\"#account_id\" IS NULL OR \"#account_id\" = '')
GROUP BY \"#distinct_id\"
UNION ALL
SELECT 'aid_solo' AS metric, \"#account_id\" AS account_id, NULL AS distinct_id, MIN({event_time}) AS first_time
FROM {event}
WHERE \"$part_date\" BETWEEN {start} AND {end}
  AND \"#account_id\" IN ({acc_in})
  AND (\"#distinct_id\" IS NULL OR \"#distinct_id\" = '')
GROUP BY \"#account_id\"
UNION ALL
SELECT 'co_occur' AS metric, \"#account_id\" AS account_id, \"#distinct_id\" AS distinct_id, MIN({event_time}) AS first_time
FROM {event}
WHERE \"$part_date\" BETWEEN {start} AND {end}
  AND \"#account_id\" IN ({acc_in})
  AND \"#distinct_id\" IN ({dis_in})
  AND \"#distinct_id\" IS NOT NULL AND \"#distinct_id\" <> ''
GROUP BY \"#account_id\", \"#distinct_id\""""


def sequence_sql(config, account_id, distinct_ids):
    """官方行为序列排查：account_id 与其割裂 distinct_id 的完整行为序列，#zone_offset 归一化 UTC0。"""
    require(isinstance(account_id, str) and account_id, "account_id is required")
    require(isinstance(distinct_ids, list) and distinct_ids and all(isinstance(v, str) and v for v in distinct_ids), "distinct_ids must be a non-empty list")
    event = table_reference(config["event_table"])
    event_name = identifier(config["event_name_column"])
    event_time = identifier(config["event_time_column"])
    dis_in = ", ".join(sql_string(v) for v in sorted(set(distinct_ids)))
    start = sql_string(config["start_date"])
    end = sql_string(config["end_date"])
    return f"""SELECT
    IF(
        \"#zone_offset\" IS NOT NULL AND \"#zone_offset\" >= -12 AND \"#zone_offset\" <= 14,
        date_add('second', cast((0 - \"#zone_offset\") * 3600 AS integer), {event_time}),
        {event_time}
    ) AS event_time_utc0,
    {event_name} AS event_name,
    {event_time} AS event_time,
    \"#lib\" AS lib,
    \"#account_id\" AS account_id,
    \"#distinct_id\" AS distinct_id
FROM {event}
WHERE \"$part_date\" BETWEEN {start} AND {end}
  AND (\"#account_id\" = {sql_string(account_id)} OR \"#distinct_id\" IN ({dis_in}))
ORDER BY event_time_utc0
LIMIT 200"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--query-type", required=True, choices=["detection", "coverage", "server-audit", "cause", "pair-timing", "sequence"])
    parser.add_argument("--output", required=True)
    parser.add_argument("--account-id")
    parser.add_argument("--reg-time")
    parser.add_argument("--pairs")
    parser.add_argument("--distinct-ids")
    args = parser.parse_args()
    try:
        with Path(args.config).open(encoding="utf-8") as handle:
            config = validate_config(json.load(handle))
        if args.query_type == "detection":
            sql = detection_sql(config)
        elif args.query_type == "coverage":
            sql = coverage_sql(config)
        elif args.query_type == "server-audit":
            sql = server_audit_sql(config)
        elif args.query_type == "pair-timing":
            require(args.pairs, "pair-timing requires --pairs")
            sql = pair_timing_sql(config, load_pairs(args.pairs))
        elif args.query_type == "sequence":
            require(args.pairs and args.account_id, "sequence requires --pairs and --account-id")
            pairs = load_pairs(args.pairs)
            distinct_ids = [pair["distinct_id"] for pair in pairs if pair["account_id"] == args.account_id]
            sql = sequence_sql(config, args.account_id, distinct_ids)
        else:
            sql = cause_sql(config, args.account_id, args.reg_time)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"sql": sql}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "query_generation", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "query_generation", "status": "SUCCESS", "message": f"{args.query_type} SQL written to {args.output}"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
