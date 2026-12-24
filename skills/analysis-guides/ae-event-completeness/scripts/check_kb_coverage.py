#!/usr/bin/env python3
"""知识库玩法词条覆盖核对：候选事件 × 项目资产（精确 → 别名），输出覆盖结论。"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_scenarios import alias_index, load_frameworks, match_event, resolve_chain
from validate_kb_candidates import validate as validate_candidates

SKELETON_IDS = {"base-game", "undetermined", "undetermined-game", "undetermined-internet"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", required=True)
    parser.add_argument("--assets", required=True)
    parser.add_argument("--category", required=True)
    parser.add_argument("--knowledge-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "knowledge"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        require(args.category not in SKELETON_IDS,
                "KB gameplay check requires a confirmed category, not skeleton/undetermined")
        candidates_doc = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
        candidates_doc["sources"] = [item if isinstance(item, str) else (item.get("name") if isinstance(item, dict) else item) for item in candidates_doc.get("sources", [])]
        validate_candidates(candidates_doc)
        assets = json.loads(Path(args.assets).read_text(encoding="utf-8"))
        frameworks = load_frameworks(Path(args.knowledge_dir))
        chain = resolve_chain(frameworks, args.category)
        aliases, reverse_aliases = alias_index(frameworks, chain)
        observed_names = {e["event_name"] for e in assets["observed_events"] if e["event_count"] > 0}
        defined_names = {e["event_name"] for e in assets.get("defined_events", [])}

        results = []
        for item in candidates_doc["candidates"]:
            if item["status"] == "pending":
                results.append({**item, "coverage": "pending_semantic", "matched_event": None})
                continue
            matched = match_event(item["suggested_event"], observed_names, aliases, reverse_aliases)
            if matched:
                coverage = "covered"
            else:
                matched = match_event(item["suggested_event"], defined_names, aliases, reverse_aliases)
                coverage = "planned_unreported" if matched else "missing"
            results.append({
                **item,
                "coverage": coverage,
                "matched_event": matched,
            })
        output = {
            "sources": candidates_doc["sources"],
            "category": args.category,
            "results": results,
            "summary": {
                "total": len(results),
                "covered": sum(1 for r in results if r["coverage"] == "covered"),
                "planned_unreported": sum(1 for r in results if r["coverage"] == "planned_unreported"),
                "missing": sum(1 for r in results if r["coverage"] == "missing"),
                "pending_semantic": sum(1 for r in results if r["coverage"] == "pending_semantic"),
            },
        }
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "kb_coverage", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    summary = output["summary"]
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "kb_coverage", "status": "SUCCESS", "message": f"{summary['total']} checked: {summary['covered']} covered, {summary['planned_unreported']} planned-unreported, {summary['missing']} missing, {summary['pending_semantic']} pending"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
