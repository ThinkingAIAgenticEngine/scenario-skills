#!/usr/bin/env python3
"""根据场景事件要求与实际事件数据计算完整性。"""
import argparse
import json
from datetime import date
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def validate_input(data):
    require(isinstance(data, dict), "input must be a JSON object")
    require(isinstance(data.get("project_id"), (str, int)), "project_id is required")
    require(data.get("scenario_source") in {"user_provided", "tracking_plan", "inferred", "framework"}, "invalid scenario_source")
    date_range = data.get("date_range")
    require(isinstance(date_range, dict), "date_range is required")
    try:
        start = date.fromisoformat(date_range["start_date"])
        end = date.fromisoformat(date_range["end_date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("date_range must use ISO YYYY-MM-DD dates") from exc
    require(start <= end, "start_date must not be after end_date")

    defined_events = data.get("defined_events")
    observed_events = data.get("observed_events")
    scenarios = data.get("business_scenarios")
    require(isinstance(defined_events, list), "defined_events must be a list")
    require(isinstance(observed_events, list), "observed_events must be a list")
    require(isinstance(scenarios, list) and scenarios, "business_scenarios must not be empty")

    defined_names = []
    for item in defined_events:
        require(isinstance(item, dict) and nonempty_string(item.get("event_name")), "invalid defined event")
        defined_names.append(item["event_name"])
    require(len(defined_names) == len(set(defined_names)), "duplicate defined event_name")

    observed_names = []
    for item in observed_events:
        require(isinstance(item, dict) and nonempty_string(item.get("event_name")), "invalid observed event")
        count = item.get("event_count")
        require(isinstance(count, int) and not isinstance(count, bool) and count >= 0, "event_count must be a non-negative integer")
        observed_names.append(item["event_name"])
    require(len(observed_names) == len(set(observed_names)), "duplicate observed event_name")

    properties = data.get("user_properties")
    if properties is not None:
        require(isinstance(properties, list), "user_properties must be a list or null")
        for prop in properties:
            require(isinstance(prop, dict) and nonempty_string(prop.get("prop_name")), "invalid user property")

    scenario_ids = []
    for scenario in scenarios:
        require(isinstance(scenario, dict), "invalid business scenario")
        require(nonempty_string(scenario.get("scenario_id")) and nonempty_string(scenario.get("name")), "scenario_id and name are required")
        required_events = scenario.get("required_events")
        required_props = scenario.get("required_user_properties", [])
        require(isinstance(required_props, list) and all(nonempty_string(p) for p in required_props), "invalid required_user_properties")
        any_of_groups = scenario.get("any_of_event_groups", [])
        require(isinstance(required_events, list) and all(nonempty_string(e) for e in required_events), "required_events must contain event names")
        require(isinstance(any_of_groups, list), "any_of_event_groups must be a list")
        require(all(isinstance(group, list) and group and all(nonempty_string(e) for e in group) for group in any_of_groups), "each any-of group must contain event names")
        require(required_events or any_of_groups, "each scenario needs at least one event requirement")
        scenario_ids.append(scenario["scenario_id"])
    require(len(scenario_ids) == len(set(scenario_ids)), "duplicate scenario_id")

    if data["scenario_source"] == "inferred":
        require(isinstance(data.get("assumptions"), list) and data["assumptions"], "inferred scenarios require explicit assumptions")
    if data["scenario_source"] == "framework":
        require(nonempty_string(data.get("framework_id")), "framework scenarios require framework_id")
    return data


def evaluate(data, low_volume_threshold=30):
    require(isinstance(low_volume_threshold, int) and low_volume_threshold >= 1, "low_volume_threshold must be >= 1")
    defined = {item["event_name"] for item in data["defined_events"]}
    observed = {item["event_name"]: item["event_count"] for item in data["observed_events"]}
    properties = data.get("user_properties")
    prop_names = {p["prop_name"] for p in properties or []}
    scenario_results = []
    new_event_map = {}
    investigation_map = {}
    low_volume_events = sorted(name for name, count in observed.items() if 0 < count < low_volume_threshold)

    def add_target(target_map, event_name, scenario_name, priority, alternatives=None):
        entry = target_map.setdefault(event_name, {
            "event_name": event_name,
            "scenario_names": [],
            "priority": priority,
            "alternatives": alternatives or [],
        })
        if scenario_name not in entry["scenario_names"]:
            entry["scenario_names"].append(scenario_name)
        if priority == "P0":
            entry["priority"] = "P0"

    for scenario in data["business_scenarios"]:
        requirements = [("required", [event]) for event in scenario["required_events"]]
        requirements.extend(("any_of", group) for group in scenario.get("any_of_event_groups", []))
        satisfied = []
        missing = []
        for kind, events in requirements:
            present = [event for event in events if observed.get(event, 0) > 0]
            if present:
                satisfied.append({"kind": kind, "required_events": events, "observed_events": present})
            else:
                missing.append({"kind": kind, "events": events})
                defined_candidates = [event for event in events if event in defined]
                if defined_candidates:
                    for event in defined_candidates:
                        add_target(investigation_map, event, scenario["name"], "P0" if kind == "required" else "P1")
                else:
                    add_target(new_event_map, events[0], scenario["name"], "P0" if kind == "required" else "P1", events[1:])

        for prop in scenario.get("required_user_properties", []):
            check = {"kind": "user_property", "prop_name": prop}
            if prop in prop_names:
                satisfied.append(check)
            else:
                missing.append({**check, "unverified": properties is None})

        total = len(satisfied) + len(missing)
        coverage = round(100 * len(satisfied) / total, 2)
        status = "supported" if not missing else ("unsupported" if not satisfied else "partial")
        scenario_results.append({
            "scenario_id": scenario["scenario_id"],
            "scenario_name": scenario["name"],
            "status": status,
            "coverage_pct": coverage,
            "satisfied_requirements": satisfied,
            "missing_requirements": missing,
        })

    return {
        "status": "SUCCESS",
        "project_id": data["project_id"],
        "date_range": data["date_range"],
        "scenario_source": data["scenario_source"],
        "assumptions": data.get("assumptions", []),
        "support_scope": "Technical coverage of events and required user properties",
        "summary": {
            "supported": sum(r["status"] == "supported" for r in scenario_results),
            "partial": sum(r["status"] == "partial" for r in scenario_results),
            "unsupported": sum(r["status"] == "unsupported" for r in scenario_results),
        },
        "scenario_results": scenario_results,
        "suggested_new_events": list(new_event_map.values()),
        "reporting_investigations": list(investigation_map.values()),
        "low_volume_warnings": low_volume_events,
        "low_volume_threshold": low_volume_threshold,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--low-volume-threshold", type=int, default=30)
    args = parser.parse_args()
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            data = validate_input(json.load(handle))
        result = evaluate(data, args.low_volume_threshold)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "input", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "evaluation", "status": "SUCCESS", "message": f"{len(result['scenario_results'])} scenarios evaluated"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
