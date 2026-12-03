#!/usr/bin/env python3
"""Validation gate: check a chart-selection recommendation is complete and legal.

Usage:
  python validate_selection.py recommendation.json

Exit codes: 0 = SUCCESS, 1 = FATAL/ERROR (per the skill status-code standard).
"""

import json
import sys

from canonical_charts import CANONICAL_CHARTS

REQUIRED_FIELDS = ("primary", "rationale")


def validate(data):
    """Return a structured check result for a recommendation dict."""
    checks = []

    if not data or not isinstance(data, dict):
        checks.append({"check": "not_empty", "status": "FATAL",
                       "message": "input is empty or not a JSON object"})
        return {"status": "FATAL", "checks": checks}

    for field in REQUIRED_FIELDS:
        if field not in data or not data.get(field):
            checks.append({"check": field, "status": "ERROR",
                           "message": "missing or empty required field '%s'" % field})

    primary = data.get("primary")
    if primary and primary not in CANONICAL_CHARTS:
        checks.append({"check": "primary_legal", "status": "ERROR",
                       "message": "primary '%s' is not a canonical chart name; "
                                  "use one of %s" % (primary, list(CANONICAL_CHARTS))})

    fatals = [c for c in checks if c["status"] == "FATAL"]
    errors = [c for c in checks if c["status"] == "ERROR"]
    status = "FATAL" if fatals else ("ERROR" if errors else "SUCCESS")
    return {"status": status, "checks": checks}


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"status": "FATAL", "checks": [
            {"check": "usage", "status": "FATAL",
             "message": "usage: validate_selection.py <recommendation.json>"}]},
            ensure_ascii=False, indent=2))
        return 1

    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)

    result = validate(data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "SUCCESS" else 1


if __name__ == "__main__":
    sys.exit(main())
