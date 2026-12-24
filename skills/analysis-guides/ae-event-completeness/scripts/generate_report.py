#!/usr/bin/env python3
"""生成事件完整性报告：品类判定、场景支撑、分级建议、结构异常、附录。"""
import argparse
import json
from pathlib import Path

from report_i18n import KNOWLEDGE, MESSAGES


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {what}: {exc}") from exc


def md(value):
    if value is None or value == "":
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ")


def load_event_metadata(knowledge_dir, framework_chain):
    """按框架链优先级查找事件及其别名对应的中文名和用途。"""
    mapping = {}
    if not knowledge_dir:
        return mapping
    for framework_id in framework_chain or []:
        path = Path(knowledge_dir) / "frameworks" / f"{framework_id}.json"
        try:
            framework = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for tier in framework.get("tiers", {}).values():
            if not isinstance(tier, list):
                continue
            for event in tier:
                name = event.get("event_name")
                if name:
                    for key in [name, *event.get("aliases", [])]:
                        mapping.setdefault(key, event)
    return mapping


def load_user_property_display_names(knowledge_dir):
    """按表格中的属性顺序读取对应的显示名。"""
    mapping = {}
    if not knowledge_dir:
        return mapping
    path = Path(knowledge_dir) / "user-properties.md"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return mapping
    for line in lines:
        if not line.startswith("|") or "---" in line:
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or cells[0] == "Property":
            continue
        names = [n.strip() for n in cells[0].split("/")]
        displays = [d.strip() for d in cells[1].split("/")]
        for index, name in enumerate(names):
            if name and name not in mapping:
                mapping[name] = displays[index] if index < len(displays) else cells[1]
    return mapping


def build_report(assets, matches, completeness, anomalies, metric_scenarios, category_info, knowledge_dir=None, kb_coverage=None):
    scenario_meta = {s["scenario_id"]: s for s in metric_scenarios["scenarios"]}
    results = completeness["scenario_results"]
    supported = [r for r in results if r["status"] == "supported"]
    partial = [r for r in results if r["status"] == "partial"]
    unsupported = [r for r in results if r["status"] == "unsupported"]

    def meta_of(row):
        return scenario_meta.get(row["scenario_id"], {})

    props_available = assets.get("user_properties") is not None
    missing_props = [c for c in matches.get("user_property_checks", []) if props_available and c["present"] is False]
    event_meta = load_event_metadata(knowledge_dir, matches.get("framework_chain", []))
    suggestions_events = []
    for event in completeness.get("suggested_new_events", []):
        purpose = event.get("purpose") or event_meta.get(event["event_name"], {}).get("purpose")
        if not purpose:
            purpose = "、".join(s["purpose"] for s in scenario_meta.values() if s["name"] in event["scenario_names"] and s.get("purpose"))
        suggestions_events.append({**event, "purpose": purpose})
    investigations = completeness.get("reporting_investigations", [])
    kb_complete = all(r.get("coverage") == "covered" for r in (kb_coverage or {}).get("results", []))
    complete = (
        bool(results) and len(supported) == len(results) and props_available
        and kb_complete and not (suggestions_events or investigations or missing_props)
    )

    tier_order = {"base": 0, "category": 1, "advanced": 2}
    scenario_tier = {r["scenario_id"]: meta_of(row=r).get("tier", "base") for r in results}
    investigations = sorted(investigations, key=lambda e: (e["priority"] != "P0", e["event_name"]))
    suggestions_events = sorted(
        suggestions_events,
        key=lambda e: (
            min((tier_order.get(scenario_tier.get(r["scenario_id"], "base"), 0)
                 for r in results if r["scenario_name"] in e["scenario_names"]), default=0),
            e["priority"] != "P0", e["event_name"],
        ),
    )
    return {
        "status": "SUCCESS",
        "project_id": assets["project_id"],
        "date_range": assets["date_range"],
        "category": category_info,
        "knowledge_version": matches.get("knowledge_version") or metric_scenarios.get("version", ""),
        "supported": supported,
        "partial": partial,
        "unsupported": unsupported,
        "complete": complete,
        "investigations": investigations,
        "suggestions_events": suggestions_events,
        "missing_user_properties": missing_props,
        "properties_available": props_available,
        "volumes": [
            {k: e.get(k) for k in ("event_name", "event_count", "user_count", "sources")}
            for e in assets["observed_events"]
        ],
        "anomalies": anomalies,
        "scenario_meta": {r["scenario_id"]: meta_of(r) for r in results},
        "event_display_names": {k: v.get("display_name") for k, v in event_meta.items()},
        "user_property_display_names": load_user_property_display_names(knowledge_dir),
        "kb_coverage": kb_coverage,
    }


def render_markdown(report, matches, metric_scenarios, locale="zh"):
    t = MESSAGES[locale]
    labels = KNOWLEDGE[locale]
    sep = "、" if locale in ("zh", "ja") else ", "

    def label(term):
        return labels.get(term, term)

    def scenario_names(event):
        return sep.join(label(name) for name in event["scenario_names"])

    assets_window = " – ".join((report["date_range"]["start_date"], report["date_range"]["end_date"]))
    cat = report["category"]
    meta = report["scenario_meta"]
    lines = [
        t["title"].format(report['project_id'], assets_window),
        "",
        t["category"],
        "",
        t["decision"].format(md(cat.get('label') or cat.get('category'))),
        t["evidence"].format(md(cat.get('evidence'))),
        t["chain"].format(' → '.join(report.get('framework_chain') or [])),
    ]
    if cat.get("undetermined"):
        lines.append(t["undetermined"])
    lines += ["", t["coverage"], ""]
    total = len(report["supported"]) + len(report["partial"]) + len(report["unsupported"])
    lines.append(t["counts"].format(total, len(report['supported']), len(report['partial']), len(report['unsupported'])))
    if not report["properties_available"]:
        lines.append(t["no_props"])
    for title, rows in ((t["supported"], report["supported"]), (t["partial"], report["partial"]), (t["unsupported"], report["unsupported"])):
        if not rows:
            continue
        lines += ["", t["group"].format(title, len(rows)), "", t["scenario_cols"], "|---|---|---|---|"]
        for row in rows:
            m = meta[row["scenario_id"]]
            gaps = []
            for miss in row.get("missing_requirements", []):
                if miss["kind"] == "user_property":
                    state = t["pending"] if miss.get("unverified") else t["missing"]
                    gaps.append(t["user_prop"].format(miss['prop_name'], state))
                else:
                    gaps.append("/".join(miss["events"]))
            lines.append(f"| {md(label(row['scenario_name']))} | {md(label(m.get('output')))} | {row['coverage_pct']}% | {md(sep.join(gaps) if gaps else t['none'])} |")

    lines += ["", t["recommendations"], ""]
    if report["complete"]:
        lines.append(t["complete"])
    else:
        if report["investigations"]:
            lines += [t["investigate"], "", t["investigate_cols"], "|---|---|---|---|"]
            for e in report["investigations"]:
                lines.append(t["investigate_row"].format(e['priority'], md(e['event_name']), md(scenario_names(e))))
        if report["suggestions_events"]:
            lines += [t["events"], "", t["event_cols"], "|---|---|---|---|---|---|"]
            for e in report["suggestions_events"]:
                display = report.get("event_display_names", {}).get(e["event_name"], "")
                purpose = e.get("purpose") or ""
                purpose = sep.join(label(part) for part in purpose.split("、"))
                lines.append(f"| {e['priority']} | {md(e['event_name'])} | {md(label(display))} | {md(purpose)} | {md(scenario_names(e))} | {md(sep.join(e.get('alternatives') or []))} |")
        if report["missing_user_properties"]:
            lines += [t["properties"], "", t["prop_cols"], "|---|---|---|"]
            for c in report["missing_user_properties"]:
                m = report["scenario_meta"].get(c["scenario_id"], {})
                display = report.get("user_property_display_names", {}).get(c["prop_name"], "")
                lines.append(f"| {md(c['prop_name'])} | {md(label(display))} | {md(label(m.get('name', c['scenario_id'])))} |")
    kb = report.get("kb_coverage")
    if kb and kb.get("results"):
        lines += ["", t["kb"], "",
                  t["kb_source"].format(sep.join(kb['sources'])),
                  "", t["kb_cols"], "|---|---|---|---|---|---|"]
        for r in kb["results"]:
            display = report.get("event_display_names", {}).get(r["suggested_event"], "")
            if r["coverage"] == "covered":
                verdict = t["covered"].format(md(r['matched_event']))
            elif r["coverage"] == "planned_unreported":
                verdict = t["planned"].format(md(r['matched_event']))
            elif r["coverage"] == "missing":
                verdict = t["uncovered"]
            else:
                verdict = t["unconfirmed"]
            lines.append(f"| {md(r['kb_term'])} | {md(r['suggested_event'])} | {md(label(display))} | {md(r['purpose'])} | {md(r['source_kb'])} / {md(r['source_page'])} | {verdict} |")
    semantic = matches.get("semantic_candidates") or []
    if semantic:
        lines += ["", t["semantic"], "",
                  t["semantic_note"],
                  "", t["semantic_cols"], "|---|---|---|"]
        for s in semantic:
            lines.append(t["semantic_row"].format(md(s['ref']), md(sep.join(s['candidates']))))

    anomalies = report["anomalies"]
    lines += ["", t["volumes"], ""]
    lines += [t["volume_cols"], "|---|---|---|---|"]
    for event in report["volumes"]:
        sources = sep.join(
            f"{md(s.get('data_source'))} / {md(s.get('lib'))}（{s['event_count']}）"
            for s in event["sources"] or []
        )
        lines.append(f"| {md(event['event_name'])} | {event['event_count']} | {md(event['user_count'])} | {sources or '—'} |")
    lines.append("")
    if any(not e["user_count"] for e in report["volumes"]):
        lines.append(t["no_users"])
    if any(not e["sources"] for e in report["volumes"]):
        lines.append(t["no_source"])
    inverted = [f for f in anomalies.get("funnel_inversions", []) if f.get("inverted")]
    freq = anomalies.get("frequency_anomalies", [])
    source = anomalies.get("source_contradictions", [])
    if not inverted and not freq and not source:
        lines.append(t["clean"])
    else:
        if inverted:
            lines += [t["inversions"], "", t["funnel_cols"], "|---|---|---|---|"]
            for f in inverted:
                for inv in f["inversions"]:
                    lines.append(f"| {md(label(f['name']))} | {md(inv['earlier']['step'])} → {md(inv['later']['step'])} | {inv['earlier']['event_count']} | {inv['later']['event_count']} |")
        if freq:
            lines += [t["frequency"], "", t["freq_cols"], "|---|---|---|---|---|"]
            for f in freq:
                lines.append(f"| {md(f['actual'])} | {f['event_count']} | {f['user_count']} | {f['avg_per_user']} | {md(label(f['note']))} |")
        if source:
            lines += [t["sources"], "", t["source_cols"], "|---|---|---|---|---|"]
            for f in source:
                lines.append(f"| {md(f['actual'])} | {f['expected_source']} | {f['observed_dominant']} | {f['dominant_share']:.0%} | {md(label(f['note']))} |")
    lines.append("")
    lines.append(t["business"])

    lines += ["", t["appendix"], ""]
    match_levels = {}
    for m in matches.get("matches", []):
        match_levels[m["level"]] = match_levels.get(m["level"], 0) + 1
    lines += [
        t["window"].format(report['date_range']['start_date'], report['date_range']['end_date']),
        t["version"].format(md(report.get('knowledge_version'))),
        t["matches"].format(match_levels.get('exact', 0), match_levels.get('alias', 0), match_levels.get('unmatched', 0)),
        t["basis"].format(md(cat.get('evidence'))),
        t["readonly"],
        "",
        t["next"],
        "",
        t["handoff"],
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True)
    parser.add_argument("--matches", required=True)
    parser.add_argument("--completeness", required=True)
    parser.add_argument("--anomalies", required=True)
    parser.add_argument("--category", required=True, help="Category JSON with category/label/evidence/undetermined")
    parser.add_argument("--kb-coverage", help="Optional JSON from check_kb_coverage.py")
    parser.add_argument("--knowledge-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "knowledge"))
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-md", required=True)
    parser.add_argument("--locale", choices=MESSAGES, default="zh")
    args = parser.parse_args()
    try:
        assets = load_json(args.assets, "assets")
        matches = load_json(args.matches, "matches")
        completeness = load_json(args.completeness, "completeness")
        anomalies = load_json(args.anomalies, "anomalies")
        category_info = load_json(args.category, "category")
        metric_scenarios = load_json(Path(args.knowledge_dir) / "metric-scenarios.json", "metric-scenarios")
        kb_coverage = load_json(args.kb_coverage, "kb-coverage") if args.kb_coverage else None
        report = build_report(assets, matches, completeness, anomalies, metric_scenarios, category_info, args.knowledge_dir, kb_coverage)
        report["framework_chain"] = matches.get("framework_chain", [])
        markdown = render_markdown(report, matches, metric_scenarios, args.locale)
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        Path(args.output_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_md).write_text(markdown, encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "report_generation", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "report_generation", "status": "SUCCESS", "message": "report written"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
