#!/usr/bin/env python3
"""复核事件完整性报告：确定性重算对比 + 待定态收口 + 必备章节。"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_i18n import MESSAGES
from build_scenarios import build_scenarios
from detect_anomalies import detect_anomalies
from evaluate_completeness import evaluate
from generate_report import build_report, md, render_markdown


def load_json(path):
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True)
    parser.add_argument("--matches", required=True)
    parser.add_argument("--completeness", required=True)
    parser.add_argument("--anomalies", required=True)
    parser.add_argument("--category", required=True)
    parser.add_argument("--kb-coverage")
    parser.add_argument("--knowledge-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "knowledge"))
    parser.add_argument("--report-json", required=True)
    parser.add_argument("--report-md", required=True)
    parser.add_argument("--locale", choices=MESSAGES, default="zh")
    args = parser.parse_args()
    t = MESSAGES[args.locale]
    checks = []
    try:
        assets = load_json(args.assets)
        matches = load_json(args.matches)
        completeness = load_json(args.completeness)
        anomalies = load_json(args.anomalies)
        category_info = load_json(args.category)
        metric_scenarios = load_json(Path(args.knowledge_dir) / "metric-scenarios.json")
        kb_coverage = load_json(args.kb_coverage) if args.kb_coverage else None
        category = matches["category"]
        if any(assets[key] != completeness[key] for key in ("project_id", "date_range")):
            raise ValueError("project or date range mismatch")
        if category_info.get("category", category) != category or (kb_coverage and kb_coverage["category"] != category):
            raise ValueError("category mismatch")
        if bool(category_info.get("undetermined")) != category.startswith("undetermined"):
            raise ValueError("undetermined flag does not match category")
        if completeness.get("scenario_source") == "framework" or category.startswith("undetermined"):
            source, rebuilt = build_scenarios(assets, category, args.knowledge_dir)
            if any(matches[k] != rebuilt[k] for k in ("framework_chain", "matches", "user_property_checks")):
                raise ValueError("framework matches differ from the asset inventory")
            result = evaluate(source, completeness["low_volume_threshold"])
            if completeness != result:
                raise ValueError("scenario coverage differs from the asset inventory")
        if anomalies != detect_anomalies(assets, matches, args.knowledge_dir):
            raise ValueError("structural anomalies differ from the asset inventory")
        expected = build_report(assets, matches, completeness, anomalies, metric_scenarios, category_info, args.knowledge_dir, kb_coverage)
        expected["framework_chain"] = matches.get("framework_chain", [])
        actual = load_json(args.report_json)
        markdown = Path(args.report_md).read_text(encoding="utf-8")
        checks.append({"check": "deterministic_report", "status": "SUCCESS" if actual == expected else "FATAL", "message": "JSON report matches deterministic rebuild"})
        checks.append({"check": "markdown_report", "status": "SUCCESS" if markdown == render_markdown(expected, matches, metric_scenarios, args.locale) else "FATAL", "message": "Markdown report matches deterministic template"})
        sections = [t[key] for key in ("category", "coverage", "recommendations", "volumes", "appendix", "next")]
        checks.append({"check": "required_sections", "status": "SUCCESS" if all(s in markdown for s in sections) else "FATAL", "message": "six required sections present"})
        if category_info.get("undetermined"):
            disclaimer_ok = t["undetermined"] in markdown
            # 上面已按待定品类重建基础场景，允许这些场景的缺口，禁止附加玩法建议。
            ok = disclaimer_ok and not (kb_coverage or {}).get("results")
            checks.append({"check": "undetermined_restriction", "status": "SUCCESS" if ok else "FATAL", "message": "undetermined category limited to basic scenarios" if ok else "invalid undetermined category report"})
        if expected["complete"]:
            checks.append({"check": "complete_verdict", "status": "SUCCESS" if t["complete"] in markdown else "FATAL", "message": "complete assets require no additions"})
        checks.append({"check": "appendix_evidence", "status": "SUCCESS" if t["basis"].format(md(category_info.get("evidence"))) in markdown and t["window"].format(assets["date_range"]["start_date"], assets["date_range"]["end_date"]) in markdown else "FATAL", "message": "appendix carries window and identification evidence"})
    except (OSError, json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
        checks.append({"check": "readable_report", "status": "FATAL", "message": str(exc)})
    status = "FATAL" if any(item["status"] == "FATAL" for item in checks) else "SUCCESS"
    print(json.dumps({"status": status, "checks": checks}, ensure_ascii=False, indent=2))
    return 1 if status == "FATAL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
