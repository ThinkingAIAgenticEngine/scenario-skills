#!/usr/bin/env python3
"""将 tracking check get 原始返回归一化为验收报告输入 results.json。"""
import argparse
import json
from pathlib import Path

EVENT_DETAIL_TYPES = {
    "unplanned_event",
    "unplanned_prop",
    "missing_prop",
    "type_not_match_prop",
    "over_prop_null_value_threshold",
}
USER_DETAIL_TYPES = {"unplanned_prop", "missing_prop", "type_not_match_prop"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_envelope(path, task_type):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    require(isinstance(data, dict), f"{path} must be a JSON object")
    if "data" in data and isinstance(data["data"], dict):
        require(data.get("ok") is True, f"{path} envelope is not ok")
        data = data["data"]
    require(isinstance(data.get("check_result"), dict), f"{path} missing check_result")
    require(isinstance(data.get("uuid"), str) and data["uuid"], f"{path} missing uuid")
    project_id = data.get("project_id")
    scope = data.get("check_scope") or {}
    require(isinstance(scope, dict) and isinstance(scope.get("check_scope") or {}, dict), f"{path} invalid check_scope")
    require(project_id is not None and scope.get("project_id", project_id) == project_id,
            f"{path} missing or inconsistent project_id")
    types = (scope.get("check_scope") or {}).get("check_data_types")
    require(types is None or (isinstance(types, list) and task_type in types), f"{path} is not a {task_type} task")
    return data


def task_meta(data, threshold_default=100):
    scope = (data.get("check_scope") or {}).get("check_scope") or {}
    meta = {
        "uuid": data["uuid"],
        "start_time": scope.get("start_time"),
        "end_time": scope.get("end_time"),
        "threshold": scope.get("prop_null_value_threshold", threshold_default),
        "has_empty_check": bool(scope.get("has_empty_check")),
        "check_time": data.get("check_time"),
    }
    if any(scope.get(k) for k in ("check_events", "event_filter", "user_filter")):
        meta["filtered"] = True
    return meta


def merge_prop(index, key, item, event=None):
    """按 (scope, prop_name) 聚合属性问题，事件列表去重保序。"""
    if key not in index:
        index[key] = item
        return item
    existing = index[key]
    # 仅在同名属性的事实不一致时，将这些值下移到各自的事件，仍按属性计数。
    facts = {k: item[k] for k in ("plan_type", "report_type", "null_rate", "threshold") if k in item}
    if facts and any(k not in existing or existing[k] != v for k, v in facts.items()):
        if "facts" not in existing["events"][0]:
            first = {k: existing.pop(k) for k in facts}
            existing["events"] = [{**e, "facts": first} for e in existing["events"]]
        event = {**event, "facts": facts}
    if event is not None and event not in existing["events"]:
        existing["events"].append(event)
    return existing


def normalize_event_task(data):
    norm = {
        "unplanned_events": [],
        "unplanned_props": [],
        "type_mismatch_props": [],
        "null_rate_props": [],
        "unreported_events": [],
        "unreported_props": [],
    }
    if data["check_result"].get("check_result_type") == "result_no_data":
        return norm, {"total": 0, "success": 0, "abnormal": 0, "unreported": 0, "no_data": True}
    results = data["check_result"].get("event_results")
    require(isinstance(results, list), "event_results must be a list")
    idx_unplanned, idx_type, idx_null, idx_missing = {}, {}, {}, {}
    stats = {"total": len(results), "success": 0, "abnormal": 0, "unreported": 0}
    for row in results:
        require(isinstance(row, dict) and row.get("event_name"), "invalid event result row")
        event = {"event_name": row["event_name"], "display_name": row.get("display_name") or ""}
        result_type = row.get("result_type")
        if result_type == "unreported":
            stats["unreported"] += 1
            norm["unreported_events"].append({**event, "category": None})
            continue
        if result_type == "success":
            stats["success"] += 1
            continue
        require(result_type == "abnormal", f"unknown event result_type: {result_type}")
        stats["abnormal"] += 1
        null_rates = {p["prop_name"]: p for p in row.get("prop_null_rates") or []}
        require(isinstance(row.get("details"), list) and row["details"], "abnormal event missing details")
        for detail in row["details"]:
            error_type = detail.get("error_type")
            require(error_type in EVENT_DETAIL_TYPES, f"unknown event error_type: {error_type}")
            props = detail.get("prop_names") or []
            if error_type == "unplanned_event":
                norm["unplanned_events"].append({**event, "evidence": "", "action_hint": None})
                continue
            require(props or error_type == "unplanned_event", f"{error_type} detail missing prop_names")
            for prop in props:
                rate_row = null_rates.get(prop) or {}
                display = rate_row.get("display_name") or ""
                if error_type == "unplanned_prop":
                    merge_prop(idx_unplanned, prop, {
                        "prop_name": prop, "display_name": display, "scope": "event",
                        "events": [event], "error_type": "unplanned_prop", "action_hint": None,
                    }, event)
                elif error_type == "missing_prop":
                    merge_prop(idx_missing, prop, {
                        "prop_name": prop, "display_name": display, "scope": "event",
                        "events": [event], "action_hint": None,
                    }, event)
                elif error_type == "type_not_match_prop":
                    merge_prop(idx_type, prop, {
                        "prop_name": prop, "display_name": display, "scope": "event",
                        "plan_type": detail.get("plan_type"), "report_type": detail.get("report_type"),
                        "null_rate": rate_row.get("prop_null_rate"), "events": [event], "action_hint": None,
                    }, event)
                elif error_type == "over_prop_null_value_threshold":
                    merge_prop(idx_null, prop, {
                        "prop_name": prop, "display_name": display, "scope": "event",
                        "null_rate": rate_row.get("prop_null_rate"),
                        "threshold": detail.get("prop_null_value_threshold"),
                        "events": [event], "action_hint": None,
                    }, event)
    norm["unplanned_props"] = sorted(idx_unplanned.values(), key=lambda x: x["prop_name"])
    norm["type_mismatch_props"] = sorted(idx_type.values(), key=lambda x: x["prop_name"])
    norm["null_rate_props"] = sorted(idx_null.values(), key=lambda x: x["prop_name"])
    norm["unreported_props"] = sorted(idx_missing.values(), key=lambda x: x["prop_name"])
    for group in ("unplanned_props", "type_mismatch_props", "null_rate_props", "unreported_props"):
        for item in norm[group]:
            item["events"] = sorted(item["events"], key=lambda e: e["event_name"])
    norm["unplanned_events"].sort(key=lambda x: x["event_name"])
    norm["unreported_events"].sort(key=lambda x: x["event_name"])
    return norm, stats


def normalize_user_task(data):
    check_result = data.get("check_result") or {}
    if check_result.get("check_result_type") == "result_no_data":
        norm = {"unplanned_props": [], "type_mismatch_props": [], "unreported_props": []}
        return norm, {"total": 0, "success": 0, "abnormal": 0, "no_data": True}
    user_result = check_result.get("user_result") or {}
    results = user_result.get("user_prop_details")
    require(isinstance(results, list), "user_result.user_prop_details must be a list")
    norm = {"unplanned_props": [], "type_mismatch_props": [], "unreported_props": []}
    stats = {"total": len(results), "success": 0, "abnormal": 0}
    for row in results:
        require(isinstance(row, dict) and row.get("prop_name"), "invalid user prop result row")
        prop = {
            "prop_name": row["prop_name"],
            "display_name": row.get("display_name") or "",
            "scope": "user",
            "events": [],
            "action_hint": None,
        }
        result_type = row.get("result_type")
        if result_type == "success":
            stats["success"] += 1
            continue
        require(result_type == "abnormal", f"unknown user result_type: {result_type}")
        stats["abnormal"] += 1
        require(isinstance(row.get("details"), list) and row["details"], "abnormal user property missing details")
        for detail in row["details"]:
            error_type = detail.get("error_type")
            require(error_type in USER_DETAIL_TYPES, f"unknown user error_type: {error_type}")
            if error_type == "unplanned_prop":
                norm["unplanned_props"].append({**prop, "error_type": "unplanned_prop"})
            elif error_type == "missing_prop":
                norm["unreported_props"].append(prop)
            elif error_type == "type_not_match_prop":
                norm["type_mismatch_props"].append({
                    **prop,
                    "plan_type": detail.get("plan_type"),
                    "report_type": detail.get("report_type"),
                    "null_rate": row.get("prop_null_rate"),
                })
    for group in norm.values():
        group.sort(key=lambda x: x["prop_name"])
    return norm, stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--event-json")
    parser.add_argument("--user-json")
    parser.add_argument("--project-name", default="")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        require(args.event_json or args.user_json, "at least one of --event-json/--user-json is required")
        results = {
            "project_id": None,
            "project_name": args.project_name,
            "event_task": None,
            "user_task": None,
            "need_fix": {"unplanned_events": [], "unplanned_props": []},
            "suggest_fix": {"type_mismatch_props": []},
            "optional_fix": {"null_rate_props": [], "unreported_events": [], "unreported_props": []},
        }
        if args.event_json:
            data = load_envelope(args.event_json, "event_data")
            results["project_id"] = data.get("project_id")
            meta = task_meta(data)
            norm, stats = normalize_event_task(data)
            meta["stats"] = stats
            results["event_task"] = meta
            results["need_fix"]["unplanned_events"] = norm["unplanned_events"]
            results["need_fix"]["unplanned_props"].extend(norm["unplanned_props"])
            results["suggest_fix"]["type_mismatch_props"].extend(norm["type_mismatch_props"])
            results["optional_fix"]["null_rate_props"] = norm["null_rate_props"]
            results["optional_fix"]["unreported_events"] = norm["unreported_events"]
            results["optional_fix"]["unreported_props"].extend(norm["unreported_props"])
        if args.user_json:
            data = load_envelope(args.user_json, "user_data")
            require(results["project_id"] in (None, data["project_id"]), "event and user project_id mismatch")
            results["project_id"] = data["project_id"]
            meta = task_meta(data)
            norm, stats = normalize_user_task(data)
            meta["stats"] = stats
            results["user_task"] = meta
            results["need_fix"]["unplanned_props"].extend(norm["unplanned_props"])
            results["suggest_fix"]["type_mismatch_props"].extend(norm["type_mismatch_props"])
            results["optional_fix"]["unreported_props"].extend(norm["unreported_props"])
        results["need_fix"]["unplanned_props"].sort(key=lambda x: (x["scope"], x["prop_name"]))
        results["suggest_fix"]["type_mismatch_props"].sort(key=lambda x: (x["scope"], x["prop_name"]))
        results["optional_fix"]["unreported_props"].sort(key=lambda x: (x["scope"], x["prop_name"]))
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "normalize", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    anomaly = (
        len(results["need_fix"]["unplanned_events"]) + len(results["need_fix"]["unplanned_props"])
        + len(results["suggest_fix"]["type_mismatch_props"])
        + len(results["optional_fix"]["null_rate_props"]) + len(results["optional_fix"]["unreported_events"])
        + len(results["optional_fix"]["unreported_props"])
    )
    print(json.dumps({"status": "SUCCESS" if anomaly else "EMPTY", "checks": [{"check": "normalize", "status": "SUCCESS", "message": f"{anomaly} anomaly items normalized"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
