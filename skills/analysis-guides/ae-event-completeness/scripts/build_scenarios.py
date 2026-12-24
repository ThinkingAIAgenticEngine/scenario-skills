#!/usr/bin/env python3
"""按品类从指标场景知识库构建评估输入：过滤场景、别名匹配实际资产、产出评估契约。"""
import argparse
import difflib
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {what}: {exc}") from exc


def load_frameworks(knowledge_dir):
    frameworks = {}
    for path in sorted(Path(knowledge_dir, "frameworks").glob("*.json")):
        fw = load_json(path, f"framework {path.name}")
        frameworks[fw["framework_id"]] = fw
    require(frameworks, "no framework files found")
    return frameworks


def alias_index(frameworks, chain):
    """构建 别名/正式名 → 框架正式名 的索引（含 extends 链），并给出 正式名 → 全部别名 的反向索引。"""
    index = {}
    reverse = {}
    for fid in chain:
        fw = frameworks[fid]
        for tier in ("base_events", "category_events", "advanced_events"):
            for entry in fw["tiers"].get(tier, []):
                index[entry["event_name"]] = entry["event_name"]
                reverse.setdefault(entry["event_name"], set()).update(entry.get("aliases", []))
                for alias in entry.get("aliases", []):
                    index.setdefault(alias, entry["event_name"])
    return index, reverse


def match_event(name, pool, aliases, reverse_aliases):
    if name in pool:
        return name
    canonical = aliases.get(name, name)
    if canonical in pool:
        return canonical
    return next((v for v in sorted(reverse_aliases.get(canonical, ())) if v in pool), None)


def resolve_chain(frameworks, category):
    """骨架继承链：品类框架在前，骨架在后。"""
    if category in ("undetermined-game",):
        chain = ["base-game"]
    elif category in ("undetermined", "undetermined-internet"):
        chain = ["internet-app"]
    else:
        require(category in frameworks, f"unknown category framework: {category}")
        chain = [category]
        parent = frameworks[category].get("extends")
        if parent:
            require(parent in frameworks, f"framework {category} extends missing: {parent}")
            chain.append(parent)
    return chain


def filter_scenarios(scenarios, category):
    undetermined = category.startswith("undetermined")
    selected = []
    for sc in scenarios:
        cat = sc.get("category")
        if undetermined:
            if cat is None and sc.get("tier") == "base":
                selected.append(sc)
            continue
        if cat is None:
            selected.append(sc)
        elif cat == "game" and category not in ("internet-app",):
            selected.append(sc)
        elif cat == category:
            selected.append(sc)
    return selected


def build_scenarios(assets, category, knowledge_dir):
    try:
        require(isinstance(assets.get("observed_events"), list), "assets.observed_events must be a list")
        require(isinstance(assets.get("defined_events"), list), "assets.defined_events must be a list")
        knowledge = Path(knowledge_dir)
        metric_scenarios = load_json(knowledge / "metric-scenarios.json", "metric-scenarios")
        frameworks = load_frameworks(knowledge)
        chain = resolve_chain(frameworks, category)
        aliases, reverse_aliases = alias_index(frameworks, chain)
        scenarios = filter_scenarios(metric_scenarios["scenarios"], category)
        require(scenarios, f"no scenarios selected for category {category}")

        triggered = {e["event_name"] for e in assets["observed_events"] if e["event_count"] > 0}
        defined = {e["event_name"] for e in assets["defined_events"]}
        actual_names = triggered | defined

        def match(name):
            for pool in (triggered, defined):
                actual = match_event(name, pool, aliases, reverse_aliases)
                if actual:
                    return actual, "exact" if actual == name else "alias"
            return name, "unmatched"

        business_scenarios = []
        matches = []
        for sc in scenarios:
            required, groups = [], []
            for ref in sc.get("required_events", []):
                actual, level = match(ref)
                required.append(actual)
                matches.append({"scenario_id": sc["scenario_id"], "ref": ref, "actual": actual, "level": level})
            for group in sc.get("any_of_event_groups", []):
                matched_group = []
                for ref in group:
                    actual, level = match(ref)
                    matched_group.append(actual)
                    matches.append({"scenario_id": sc["scenario_id"], "ref": ref, "actual": actual, "level": level})
                groups.append(matched_group)
            business_scenarios.append({
                "scenario_id": sc["scenario_id"],
                "name": sc["name"],
                "required_events": required,
                "any_of_event_groups": groups,
                "required_user_properties": sc.get("required_user_properties", []),
            })

        properties = assets.get("user_properties")
        actual_props = {p["prop_name"] for p in properties or []}
        prop_checks = []
        for sc in scenarios:
            for prop in sc.get("required_user_properties", []):
                prop_checks.append({
                    "scenario_id": sc["scenario_id"],
                    "prop_name": prop,
                    "present": prop in actual_props if properties is not None else None,
                })

        # 语义候选：未命中的框架事件，从实际事件中找名称相近者，留给 Agent + 用户确认（不参与覆盖判定）
        semantic_candidates = []
        unmatched_refs = sorted({m["ref"] for m in matches if m["level"] == "unmatched"})
        for ref in unmatched_refs:
            close = difflib.get_close_matches(ref, sorted(actual_names), n=3, cutoff=0.55)
            if close:
                semantic_candidates.append({"ref": ref, "candidates": close})

        output = {
            "project_id": assets["project_id"],
            "scenario_source": "framework",
            "framework_id": metric_scenarios.get("knowledge_id", "metric-scenarios") + "@" + metric_scenarios.get("version", "?"),
            "date_range": assets["date_range"],
            "defined_events": assets["defined_events"],
            "observed_events": assets["observed_events"],
            "user_properties": properties,
            "business_scenarios": business_scenarios,
            "assumptions": [],
        }
        match_doc = {
            "category": category,
            "framework_chain": chain,
            "scenario_count": len(scenarios),
            "matches": matches,
            "user_property_checks": prop_checks,
            "unmatched_framework_events": sorted({m["ref"] for m in matches if m["level"] == "unmatched"}),
            "semantic_candidates": semantic_candidates,
        }
        return output, match_doc
    except KeyError as exc:
        raise ValueError(f"missing scenario input: {exc}") from exc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True, help="Asset inventory JSON")
    parser.add_argument("--knowledge-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "knowledge"))
    parser.add_argument("--category", required=True, help="framework_id or undetermined / undetermined-game / undetermined-internet")
    parser.add_argument("--output", required=True, help="Input JSON for evaluate_completeness")
    parser.add_argument("--matches", required=True, help="Output file for match details")
    args = parser.parse_args()
    try:
        assets = load_json(args.assets, "assets")
        output, match_doc = build_scenarios(assets, args.category, args.knowledge_dir)
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        Path(args.matches).parent.mkdir(parents=True, exist_ok=True)
        Path(args.matches).write_text(json.dumps(match_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "scenario_build", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    unmatched = len(match_doc["unmatched_framework_events"])
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "scenario_build", "status": "SUCCESS", "message": f"{match_doc['scenario_count']} scenarios, {unmatched} unmatched framework events"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
