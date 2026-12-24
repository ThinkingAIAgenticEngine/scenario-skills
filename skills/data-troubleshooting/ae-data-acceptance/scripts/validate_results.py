#!/usr/bin/env python3
"""分阶段校验归一化结果、来源证据和最终分类。"""
import argparse
import json
from pathlib import Path

CATEGORIES = {"test", "business"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def has_source_evidence(value):
    if not nonempty(value):
        return False
    if value.strip() in ("NO_ROWS", "窗口内未查询到该事件数据"):
        return True
    return "#lib" in value and "#data_source" in value and "失败" not in value


def check_task(task, name):
    require(isinstance(task, dict), f"{name} must be an object")
    require(nonempty(task.get("uuid")), f"{name}.uuid is required")
    stats = task.get("stats")
    require(isinstance(stats, dict) and isinstance(stats.get("total"), int), f"{name}.stats.total is required")


def check_event_ref(event, where):
    require(isinstance(event, dict) and nonempty(event.get("event_name")), f"invalid event ref in {where}")
    require(isinstance(event.get("display_name"), str), f"display_name must be a string in {where}")


def property_facts(row, key):
    events = row.get("events") or []
    if key in row:
        require(all("facts" not in e for e in events), "cannot mix property and per-event facts")
        return [row]
    require(events and all(isinstance(e.get("facts"), dict) for e in events), f"missing {key} or per-event facts")
    return [e["facts"] for e in events]


def validate_results(data, stage="complete"):
    require(isinstance(data, dict), "results must be a JSON object")
    require(data.get("project_id") is not None, "project_id is required")
    require(data.get("event_task") or data.get("user_task"), "at least one task is required")
    if data.get("event_task"):
        check_task(data["event_task"], "event_task")
    if data.get("user_task"):
        check_task(data["user_task"], "user_task")
    need = data.get("need_fix") or {}
    suggest = data.get("suggest_fix") or {}
    optional = data.get("optional_fix") or {}
    for row in need.get("unplanned_events") or []:
        check_event_ref(row, "unplanned_events")
        if stage in ("evidence", "complete"):
            require(has_source_evidence(row.get("evidence")), f"unplanned event {row['event_name']} missing source evidence")
        hint = row.get("action_hint")
        require(hint is None or isinstance(hint, str), "action_hint must be a string or null")
    for row in need.get("unplanned_props") or []:
        require(nonempty(row.get("prop_name")), "unplanned prop missing prop_name")
        require(row.get("scope") in {"event", "user"}, "unplanned prop scope must be event or user")
        require(nonempty(row.get("error_type")), "unplanned prop missing error_type evidence")
        for event in row.get("events") or []:
            check_event_ref(event, "unplanned_props.events")
    for row in suggest.get("type_mismatch_props") or []:
        require(nonempty(row.get("prop_name")), "type mismatch missing prop_name")
        require(row.get("scope") in {"event", "user"}, "type mismatch scope must be event or user")
        events = row.get("events") or []
        require(row["scope"] == "user" or events, "event type mismatch must reference events")
        for event in events:
            check_event_ref(event, "type_mismatch_props.events")
        for facts in property_facts(row, "plan_type"):
            require(nonempty(facts.get("plan_type")) and nonempty(facts.get("report_type")), f"type mismatch {row.get('prop_name')} requires plan_type and report_type")
    for row in optional.get("null_rate_props") or []:
        require(nonempty(row.get("prop_name")), "null-rate prop missing prop_name")
        require(isinstance(row.get("events"), list) and row["events"], f"null-rate prop {row.get('prop_name')} must reference events")
        for event in row["events"]:
            check_event_ref(event, "null_rate_props.events")
        for facts in property_facts(row, "null_rate"):
            require(isinstance(facts.get("null_rate"), (int, float)), f"null-rate prop {row.get('prop_name')} missing null_rate")
    for row in optional.get("unreported_events") or []:
        check_event_ref(row, "unreported_events")
        category = row.get("category")
        if stage == "complete":
            require(category in CATEGORIES, f"unreported event {row['event_name']} category is required (test or business) before report generation")
        else:
            require(category is None or category in CATEGORIES, f"unreported event {row['event_name']} category must be test or business")
    for row in optional.get("unreported_props") or []:
        require(nonempty(row.get("prop_name")), "unreported prop missing prop_name")
        require(row.get("scope") in {"event", "user"}, "unreported prop scope must be event or user")
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("--stage", choices=["candidates", "evidence", "complete"], default="complete")
    args = parser.parse_args()
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            data = json.load(handle)
        validate_results(data, stage=args.stage)
        anomaly = (
            len((data.get("need_fix") or {}).get("unplanned_events") or [])
            + len((data.get("need_fix") or {}).get("unplanned_props") or [])
            + len((data.get("suggest_fix") or {}).get("type_mismatch_props") or [])
            + len((data.get("optional_fix") or {}).get("null_rate_props") or [])
            + len((data.get("optional_fix") or {}).get("unreported_events") or [])
            + len((data.get("optional_fix") or {}).get("unreported_props") or [])
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "result_contract", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS" if anomaly else "EMPTY", "checks": [{"check": "result_contract", "status": "SUCCESS", "message": f"{anomaly} anomaly items, stage={args.stage}"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
