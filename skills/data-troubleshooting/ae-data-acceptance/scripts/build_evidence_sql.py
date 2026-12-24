#!/usr/bin/env python3
"""生成未规划事件的来源证据 SQL：最新 10 条的 #lib / #data_source。"""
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


def table_reference(value):
    require(isinstance(value, str) and TABLE_REF.fullmatch(value), "table reference must be an exact sql-table discovery result")
    return value


def iso_date(value, field):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must use YYYY-MM-DD") from exc


def evidence_sql(config, event_name):
    table = table_reference(config["event_table"])
    time_filter = ""
    if "start_time" in config or "end_time" in config:
        fmt = "%Y-%m-%d %H:%M:%S"
        lower = datetime.strptime(str(config.get("start_time")), fmt)
        upper = datetime.strptime(str(config.get("end_time")), fmt)
        require(lower < upper, "start_time must be before end_time")
        start, end = lower.date(), (upper - timedelta(seconds=1)).date()
        time_filter = (
            f"\n  AND \"#event_time\" >= TIMESTAMP '{lower:{fmt}}'"
            f"\n  AND \"#event_time\" < TIMESTAMP '{upper:{fmt}}'"
        )
    else:
        start = iso_date(config.get("start_date"), "start_date")
        end = iso_date(config.get("end_date"), "end_date")
        require(start <= end, "start_date must not be after end_date")
    limit = config.get("limit", 10)
    require(isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= 100, "limit must be 1..100")
    return f"""SELECT
    "#lib" AS lib,
    "#data_source" AS data_source,
    "#event_time" AS event_time
FROM {table}
WHERE "$part_event" = {sql_string(event_name)}
  AND "$part_date" BETWEEN {sql_string(start.isoformat())} AND {sql_string(end.isoformat())}{time_filter}
ORDER BY "#event_time" DESC
LIMIT {limit}"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, help="JSON: event_table, start_time and exclusive end_time, or start_date and end_date for full days, optional limit")
    parser.add_argument("--event-name", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        with Path(args.config).open(encoding="utf-8") as handle:
            config = json.load(handle)
        require(isinstance(config, dict), "config must be a JSON object")
        sql = evidence_sql(config, args.event_name)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"sql": sql}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "query_generation", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "query_generation", "status": "SUCCESS", "message": f"evidence SQL written to {args.output}"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
