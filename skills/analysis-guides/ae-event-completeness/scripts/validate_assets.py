#!/usr/bin/env python3
"""校验资产盘点 assets.json 的结构契约。"""
import argparse
import json
from datetime import date
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    args = parser.parse_args()
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            data = json.load(handle)
        require(isinstance(data, dict), "assets must be a JSON object")
        require(data.get("project_id") is not None, "project_id is required")
        dr = data.get("date_range")
        require(isinstance(dr, dict), "date_range is required")
        start = date.fromisoformat(dr["start_date"])
        end = date.fromisoformat(dr["end_date"])
        require(start <= end, "start_date must not be after end_date")

        require(isinstance(data.get("defined_events"), list), "defined_events must be a list")
        for e in data["defined_events"]:
            require(isinstance(e, dict) and nonempty(e.get("event_name")), "invalid defined event")

        observed = data.get("observed_events")
        require(isinstance(observed, list) and observed, "observed_events must be a non-empty list")
        for e in observed:
            require(isinstance(e, dict) and nonempty(e.get("event_name")), "invalid observed event")
            require(is_count(e.get("event_count")), f"{e.get('event_name')}: event_count must be a non-negative integer")
            if e.get("user_count") is not None:
                require(is_count(e["user_count"]), f"{e.get('event_name')}: user_count must be a non-negative integer")
            if e.get("sources") is not None:
                require(isinstance(e["sources"], list), f"{e.get('event_name')}: sources must be a list")
                for s in e["sources"]:
                    require(isinstance(s, dict) and is_count(s.get("event_count")), "invalid source entry")

        if data.get("user_properties") is not None:
            require(isinstance(data["user_properties"], list), "user_properties must be a list")
            for p in data["user_properties"]:
                require(isinstance(p, dict) and nonempty(p.get("prop_name")), "invalid user property")
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "assets_contract", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    n = len(data["observed_events"])
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "assets_contract", "status": "SUCCESS", "message": f"{n} observed events, {len(data['defined_events'])} defined events"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
