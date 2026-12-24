#!/usr/bin/env python3
"""生成资产盘点 SQL：事件触发次数/人数、来源分布。"""
import argparse
import json
import re
from datetime import date
from pathlib import Path

TABLE_REF = re.compile(r'^(?:"(?:[^"]|"")+"|[A-Za-z_][A-Za-z0-9_]*)(?:\.(?:"(?:[^"]|"")+"|[A-Za-z_][A-Za-z0-9_]*)){0,2}$')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sql_string(value):
    require(isinstance(value, str) and value != "", "SQL string values must not be empty")
    return "'" + value.replace("'", "''") + "'"


def table_reference(value):
    require(isinstance(value, str) and TABLE_REF.fullmatch(value), "table reference must be an exact sql-table discovery result")
    return value


def validate_config(config):
    require(isinstance(config, dict), "config must be a JSON object")
    table_reference(config.get("event_table"))
    try:
        start = date.fromisoformat(config["start_date"])
        end = date.fromisoformat(config["end_date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("start_date/end_date must use YYYY-MM-DD") from exc
    require(start <= end, "start_date must not be after end_date")
    return config


def volume_sql(config):
    return f"""SELECT
    "$part_event" AS event_name,
    COUNT(*) AS event_count,
    COUNT(DISTINCT "#user_id") AS user_count
FROM {table_reference(config['event_table'])}
WHERE "$part_date" BETWEEN {sql_string(config['start_date'])} AND {sql_string(config['end_date'])}
GROUP BY "$part_event"
ORDER BY event_count DESC, event_name"""


def source_sql(config):
    return f"""SELECT
    "$part_event" AS event_name,
    "#data_source" AS data_source,
    "#lib" AS lib,
    COUNT(*) AS event_count
FROM {table_reference(config['event_table'])}
WHERE "$part_date" BETWEEN {sql_string(config['start_date'])} AND {sql_string(config['end_date'])}
GROUP BY "$part_event", "#data_source", "#lib"
ORDER BY event_name, event_count DESC"""


QUERIES = {"volume": volume_sql, "source": source_sql}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, help="JSON: event_table, start_date, end_date")
    parser.add_argument("--query-type", required=True, choices=sorted(QUERIES))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        with Path(args.config).open(encoding="utf-8") as handle:
            config = validate_config(json.load(handle))
        sql = QUERIES[args.query_type](config)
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
