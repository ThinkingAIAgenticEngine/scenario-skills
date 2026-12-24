#!/usr/bin/env python3
"""复核报告内容、按账号合并明细和空结果口径。"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_i18n import MESSAGES
from generate_report import (
    build_report, render_markdown, sequence_files,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("report_json")
    parser.add_argument("report_md")
    parser.add_argument("--locale", choices=MESSAGES, default="zh")
    args = parser.parse_args()
    t = MESSAGES[args.locale]
    checks = []
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            source = json.load(handle)
        with Path(args.report_json).open(encoding="utf-8") as handle:
            actual = json.load(handle)
        markdown = Path(args.report_md).read_text(encoding="utf-8")
        expected = build_report(source, args.locale)
        checks.append({"check": "deterministic_report", "status": "SUCCESS" if actual == expected else "FATAL", "message": "JSON report matches confirmed rules"})
        checks.append({"check": "markdown_report", "status": "SUCCESS" if markdown == render_markdown(expected, args.locale) else "FATAL", "message": "Markdown report matches confirmed template"})
        if actual != expected:
            raise ValueError("report JSON differs from the validated results")
        split_accounts = {str(row["account_id"]) for row in source.get("split_rows", [])}
        finding_accounts = [str(row.get("account_id")) for row in actual.get("findings", [])]
        excluded_accounts = [str(row.get("account_id")) for row in actual.get("excluded_accounts", [])]
        merged_ok = (
            len(finding_accounts) == len(set(finding_accounts))
            and len(excluded_accounts) == len(set(excluded_accounts))
            and not (set(finding_accounts) & set(excluded_accounts))
            and set(finding_accounts) | set(excluded_accounts) == split_accounts
            and actual["summary"]["confirmed_split_users"] == len(split_accounts)
            and actual["summary"]["confirmed_split_pairs"] == len(source["split_rows"])
        )
        checks.append({"check": "merged_by_account", "status": "SUCCESS" if merged_ok else "FATAL", "message": "one detail row per split account; findings plus client-excluded accounts cover all split accounts"})
        allowed = {t["server"], t["property"]}
        valid_types = all(
            (row["problem_type"] in allowed and row["problem_types"] == [row["problem_type"]])
            or (row["problem_type"] == t["unresolved"] and row["pending_reason"] and not row["problem_types"])
            for row in actual["findings"]
        )
        checks.append({"check": "problem_types", "status": "SUCCESS" if valid_types else "FATAL",
                       "message": "only verified causes can receive a cause label"})
        insufficient = source.get("check_mode") == "recheck" and source["post_fix_account_events"] == 0
        verdict_ok = (t["healthy"] in markdown) == (not split_accounts and not insufficient)
        if insufficient:
            verdict_ok = verdict_ok and actual["status"] == "INSUFFICIENT_DATA" and t["insufficient"] in markdown
        checks.append({"check": "binding_verdict", "status": "SUCCESS" if verdict_ok else "FATAL",
                       "message": "binding verdict must reflect all split accounts and recheck coverage"})
        if source.get("check_mode") == "recheck":
            scope_valid = actual.get("fix_time") == source.get("fix_time") and t["scope"].format(source["fix_time"], source["post_fix_account_events"]) in markdown
            checks.append({"check": "recheck_scope", "status": "SUCCESS" if scope_valid else "FATAL", "message": "recheck is limited to users after fix_time"})
        needs_distinct_fix = bool(source["server_missing_rows"]) or any(t["server"] in row["problem_types"] or t["property"] in row["problem_types"] for row in expected["findings"])
        if needs_distinct_fix:
            checks.append({"check": "distinct_id_remediation", "status": "SUCCESS" if "getDistinctId" in markdown and t["include_id"] in markdown else "FATAL", "message": "confirmed remediation template is present"})
        sequences_dir = Path(args.report_md).resolve().parent / "sequences"
        names = {item["sequence_file"] for item in expected["findings"]}
        files = {path.name for path in sequences_dir.glob("*.sql")} if sequences_dir.is_dir() else set()
        sequences_ok = not sequences_dir.is_symlink() and names == files and all(
            not (sequences_dir / name).is_symlink() and (sequences_dir / name).is_file()
            and (sequences_dir / name).read_text(encoding="utf-8") == sql
            for name, sql in sequence_files(expected)
        )
        checks.append({"check": "sequences_generated", "status": "SUCCESS" if sequences_ok else "FATAL",
                       "message": "sequence files must match final findings and their generated SQL exactly"})
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        checks.append({"check": "readable_report", "status": "FATAL", "message": str(exc)})
    status = "FATAL" if any(item["status"] == "FATAL" for item in checks) else "SUCCESS"
    print(json.dumps({"status": status, "checks": checks}, ensure_ascii=False, indent=2))
    return 1 if status == "FATAL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
