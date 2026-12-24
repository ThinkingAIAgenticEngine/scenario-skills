#!/usr/bin/env python3
"""验证事件完整性分析的标准化输入。"""
import argparse
import json
from pathlib import Path

from evaluate_completeness import validate_input


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    args = parser.parse_args()
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            data = validate_input(json.load(handle))
        scenarios = len(data["business_scenarios"])
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        result = {"status": "FATAL", "checks": [{"check": "input_contract", "status": "FATAL", "message": str(exc)}]}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "input_contract", "status": "SUCCESS", "message": f"{scenarios} scenarios validated"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
