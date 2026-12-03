#!/usr/bin/env python3
"""Step 4 verification gate: check consistency between the final CSV and the summary.

Usage: python validate_result.py --csv <csv> --summary <summary.json>
Exit code: 0 = PASS, 1 = FATAL
Output: JSON to stdout
"""
import argparse
import csv
import json
import sys

from run_governance import CSV_HEADER, SUGGEST


def check_csv(path, checks):
    row_count = 0
    try:
        with open(path, encoding='utf-8-sig', newline='') as f:
            reader = csv.reader(f, strict=True)
            if next(reader, None) != CSV_HEADER:
                raise ValueError("CSV is empty or its 12-column header is invalid")

            for row_count, row in enumerate(reader, start=1):
                if len(row) != len(CSV_HEADER):
                    raise ValueError(f"Invalid column count in data row {row_count}")
                if not row[0].strip() or row[6] not in {'事件', '用户'}:
                    raise ValueError(f"Invalid property key in data row {row_count}")
                if row[10] not in SUGGEST:
                    raise ValueError(f"Invalid category in data row {row_count}")
    except (OSError, ValueError, csv.Error) as exc:
        checks.append({"check": "csv", "status": "FATAL", "message": str(exc)})
    else:
        checks.append({"check": "csv", "status": "PASS", "message": f"CSV structure valid: {row_count} rows"})
    return row_count


def check_summary(path, row_count, checks):
    try:
        with open(path, encoding='utf-8') as f:
            summary = json.load(f)
        if not isinstance(summary, dict):
            raise ValueError("Summary must be a JSON object")

        problem_count = summary.get('problem_count')
        if type(problem_count) is not int or problem_count != row_count:
            raise ValueError(f"Summary problem_count must match the CSV row count of {row_count}")

        status = summary.get('status')
        issues = summary.get('issues', [])
        if not isinstance(issues, list) or any(not isinstance(issue, str) or not issue.strip() for issue in issues):
            raise ValueError("Summary issues must be a list of nonempty messages")
        if not issues and any(summary.get(field) for field in
                              ('window_scan_skipped', 'related_events_failed', 'user_prop_note')):
            raise ValueError("Summary reports incomplete coverage without recorded issues")
        consistent = (
            status == 'SUCCESS' and row_count > 0 and not issues
            or status == 'EMPTY' and row_count == 0 and not issues
            or status == 'PARTIAL' and bool(issues)
        )
        if not consistent:
            raise ValueError("Summary status is invalid or inconsistent with the result and issues")
    except (OSError, ValueError) as exc:
        checks.append({"check": "summary", "status": "FATAL", "message": str(exc)})
        return None

    checks.append({"check": "summary", "status": "PASS", "message": f"Summary status valid: {status}"})
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv', required=True)
    ap.add_argument('--summary', required=True)
    args = ap.parse_args()

    checks = []
    row_count = check_csv(args.csv, checks)
    summary_status = check_summary(args.summary, row_count, checks)
    fatal = any(check['status'] == 'FATAL' for check in checks)
    status = 'FATAL' if fatal else ('PARTIAL' if summary_status == 'PARTIAL' else 'SUCCESS')
    result = {"status": status, "row_count": row_count, "checks": checks}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if fatal else 0


if __name__ == '__main__':
    sys.exit(main())
