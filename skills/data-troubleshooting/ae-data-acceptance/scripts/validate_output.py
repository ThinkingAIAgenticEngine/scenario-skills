#!/usr/bin/env python3
"""复核验收报告内容：确定性重算对比、分级计数、证据与附录必备要素。"""
import argparse
import json
from pathlib import Path

from report_i18n import MESSAGES

from generate_report import build_report, render_markdown
from validate_results import has_source_evidence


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
        overview = actual.get("overview") or []
        need = actual.get("need_fix") or {}
        suggest = actual.get("suggest_fix") or {}
        optional = actual.get("optional_fix") or {}
        counts_ok = (
            len(overview) == 3
            and overview[0]["count"] == len(need.get("unplanned_events") or []) + len(need.get("unplanned_props") or [])
            and overview[1]["count"] == len(suggest.get("type_mismatch_props") or [])
            and overview[2]["count"] == len(optional.get("null_rate_props") or []) + len(optional.get("unreported_events") or []) + len(optional.get("unreported_props") or [])
        )
        checks.append({"check": "overview_counts", "status": "SUCCESS" if counts_ok else "FATAL", "message": "overview counts equal section contents"})
        evidence_ok = all(has_source_evidence(e.get("evidence")) for e in source["need_fix"]["unplanned_events"])
        checks.append({"check": "unplanned_evidence", "status": "SUCCESS" if evidence_ok else "FATAL", "message": "every unplanned event carries source evidence"})
        uuids = [task["uuid"] for task in (actual.get("event_task"), actual.get("user_task")) if task]
        appendix_ok = all(uuid in markdown for uuid in uuids) and t["readonly"] in markdown
        checks.append({"check": "appendix", "status": "SUCCESS" if appendix_ok else "FATAL", "message": "appendix carries task UUIDs and read-only statement"})
        if not any(row["count"] for row in overview):
            tasks = [t for t in (source.get("event_task"), source.get("user_task")) if t]
            comparable = all(t["stats"]["total"] and not t["stats"].get("no_data") for t in tasks)
            verdict_ok = any(line in (t["passed_scope"], t["passed"]) for line in markdown.splitlines()) == comparable
            checks.append({"check": "empty_message", "status": "SUCCESS" if verdict_ok else "FATAL", "message": "pass verdict requires comparable data"})
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        checks.append({"check": "readable_report", "status": "FATAL", "message": str(exc)})
    status = "FATAL" if any(item["status"] == "FATAL" for item in checks) else "SUCCESS"
    print(json.dumps({"status": status, "checks": checks}, ensure_ascii=False, indent=2))
    return 1 if status == "FATAL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
