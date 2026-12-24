#!/usr/bin/env python3
"""复核场景覆盖结果和新增事件建议是否完整。"""
import argparse
import json
from pathlib import Path

from evaluate_completeness import evaluate, validate_input


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--low-volume-threshold", type=int, default=30)
    args = parser.parse_args()
    checks = []
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            source = validate_input(json.load(handle))
        with Path(args.output).open(encoding="utf-8") as handle:
            actual = json.load(handle)
        expected = evaluate(source, args.low_volume_threshold)
        for field in ("project_id", "date_range", "scenario_results", "suggested_new_events", "reporting_investigations", "summary"):
            checks.append({
                "check": field,
                "status": "SUCCESS" if actual.get(field) == expected[field] else "FATAL",
                "message": "matches deterministic evaluation" if actual.get(field) == expected[field] else "does not match deterministic evaluation",
            })
        scenario_ids = {item["scenario_id"] for item in source["business_scenarios"]}
        actual_ids = {item.get("scenario_id") for item in actual.get("scenario_results", [])}
        checks.append({
            "check": "all_scenarios_covered",
            "status": "SUCCESS" if actual_ids == scenario_ids else "FATAL",
            "message": "every scenario has exactly one result" if actual_ids == scenario_ids else "scenario coverage mismatch",
        })
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        checks.append({"check": "readable_output", "status": "FATAL", "message": str(exc)})
    status = "FATAL" if any(c["status"] == "FATAL" for c in checks) else "SUCCESS"
    print(json.dumps({"status": status, "checks": checks}, ensure_ascii=False, indent=2))
    return 1 if status == "FATAL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
