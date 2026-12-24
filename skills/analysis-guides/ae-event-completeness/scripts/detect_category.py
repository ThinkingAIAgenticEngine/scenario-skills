#!/usr/bin/env python3
"""品类信号初判：基于资产清单给出品类假设与证据，供 Agent 复核与用户确认。"""
import argparse
import json
from pathlib import Path


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {what}: {exc}") from exc


def hits(names, exact_list, prefixes):
    strong = sorted(n for n in names for s in exact_list if n == s)
    prefix_hits = sorted(n for n in names for p in prefixes if n.startswith(p) and n not in strong)
    return sorted(set(strong + prefix_hits))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True)
    parser.add_argument("--knowledge-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "knowledge"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        assets = load_json(args.assets, "assets")
        signals = load_json(Path(args.knowledge_dir) / "category-signals.json", "category-signals")
        event_names = {e["event_name"] for e in assets.get("observed_events", [])}
        event_names |= {e["event_name"] for e in assets.get("defined_events", [])}
        prop_names = {p["prop_name"] for p in assets.get("user_properties") or []}

        gs = signals["game_signals"]
        game_strong = sorted(event_names & set(gs["strong"]))
        game_weak = sorted(prop_names & set(gs["weak_props"]))
        is_game = bool(game_strong) or len(game_weak) >= 2

        proposals = []
        for category, rule in signals["categories"].items():
            strong_hits = hits(event_names, rule["strong"], rule.get("strong_prefixes", []))
            weak_hits = hits(event_names, rule["weak"], [])
            if strong_hits or len(weak_hits) >= 2:
                proposals.append({
                    "category": category,
                    "strong_hits": strong_hits,
                    "weak_hits": weak_hits,
                    "score": len(strong_hits) * 2 + len(weak_hits),
                })
        proposals.sort(key=lambda p: -p["score"])

        tied = len(proposals) > 1 and proposals[0]["score"] == proposals[1]["score"]
        if proposals and not tied:
            suggested = proposals[0]["category"]
            undetermined = False
        else:
            suggested = "undetermined-game" if is_game else "undetermined-internet"
            undetermined = True
        result = {
            "suggested": suggested,
            "undetermined": undetermined,
            "is_game": is_game,
            "game_signal_hits": {"strong": game_strong, "weak_props": game_weak},
            "proposals": proposals,
            "note": "Review signals with the user. No matches or tied scores leave the category undetermined.",
        }
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "category_detection", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "category_detection", "status": "SUCCESS", "message": f"suggested={result['suggested']}, undetermined={result['undetermined']}, proposals={len(result['proposals'])}"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
