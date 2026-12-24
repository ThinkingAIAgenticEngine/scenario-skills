#!/usr/bin/env python3
"""生成知识库玩法词条检索计划：品类框架 → grep 关键词集与 sources/paths 占位。"""
import argparse
import json
from report_i18n import KNOWLEDGE
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--category", required=True, help="Confirmed category framework ID")
    parser.add_argument("--knowledge-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "knowledge"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--locale", choices=KNOWLEDGE, default="zh")
    args = parser.parse_args()
    try:
        require(args.category not in {"base-game", "undetermined", "undetermined-game", "undetermined-internet"},
                "Gameplay queries require a confirmed category")
        path = Path(args.knowledge_dir) / "frameworks" / f"{args.category}.json"
        framework = json.loads(path.read_text(encoding="utf-8"))
        keywords = []
        for tier in framework.get("tiers", {}).values():
            if not isinstance(tier, list):
                continue
            for event in tier:
                display = event.get("display_name")
                keyword = KNOWLEDGE[args.locale].get(display, display)
                if keyword and keyword not in keywords:
                    keywords.append(keyword)
        require(keywords, f"No gameplay keywords for {args.category}")
        plan = {
            "category": args.category,
            "keywords": keywords,
            "sources": [],
            "paths": [],
            "note": "Use confirmed knowledge base names in sources and +index page paths in paths. Confirm before +grep.",
        }
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "kb_query_plan", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "kb_query_plan", "status": "SUCCESS", "message": f"{len(keywords)} keywords for {args.category}"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
