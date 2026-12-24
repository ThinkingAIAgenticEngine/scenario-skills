#!/usr/bin/env python3
"""校验知识库玩法词条候选清单契约（Step 4.5 判断字段门禁）。"""
import argparse
import json
import sys
from pathlib import Path

STATUSES = {"confirmed", "pending"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate(data):
    require(isinstance(data, dict), "kb candidates must be a JSON object")
    require(isinstance(data.get("sources"), list) and data["sources"], "sources must be a non-empty list (the confirmed knowledge bases)")
    require(all(nonempty(item) for item in data["sources"]), "every sources item must be a knowledge-base name string")
    candidates = data.get("candidates")
    require(isinstance(candidates, list), "candidates must be a list")
    seen = set()
    for item in candidates:
        require(isinstance(item, dict), "invalid candidate entry")
        require(nonempty(item.get("kb_term")), "candidate.kb_term is required")
        require(nonempty(item.get("suggested_event")), "candidate.suggested_event is required")
        require(nonempty(item.get("purpose")), "candidate.purpose is required")
        require(nonempty(item.get("source_kb")), "candidate.source_kb is required")
        require(nonempty(item.get("source_page")), "candidate.source_page is required")
        status = item.get("status")
        require(status in STATUSES, f"status must be one of {sorted(STATUSES)}")
        key = (item["kb_term"], item["suggested_event"])
        require(key not in seen, f"duplicate candidate {key}")
        seen.add(key)
    return candidates


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    args = parser.parse_args()
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            data = json.load(handle)
        candidates = validate(data)
        count = len(candidates)
        pending = sum(1 for item in candidates if item["status"] == "pending")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "kb_candidates_contract", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "kb_candidates_contract", "status": "SUCCESS", "message": f"{count} candidates, {pending} pending"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
