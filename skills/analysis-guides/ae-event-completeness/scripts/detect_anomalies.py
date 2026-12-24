#!/usr/bin/env python3
"""结构性异常检测：漏斗倒挂、人均次数异常、来源结构矛盾。"""
import argparse
import json
from pathlib import Path

CLIENT_HINTS = ("ios", "android", "client", "miniapp", "mini_program", "h5", "web", "flutter", "unity", "unreal", "cocos", "wechat")
SERVER_HINTS = ("restful", "server", "java", "python", "go", "golang", "php", "node", "logbus", "import", "openapi")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {what}: {exc}") from exc


def side_of(data_source, lib):
    text = f"{data_source or ''} {lib or ''}".lower()
    if any(h in text for h in SERVER_HINTS):
        return "server"
    if any(h in text for h in CLIENT_HINTS):
        return "client"
    return "unknown"


def detect_anomalies(assets, matches, knowledge_dir):
    try:
        knowledge = Path(knowledge_dir)
        frameworks = {}
        for path in sorted(Path(knowledge, "frameworks").glob("*.json")):
            fw = load_json(path, f"framework {path.name}")
            frameworks[fw["framework_id"]] = fw
        chain = matches["framework_chain"]

        observed = {e["event_name"]: e for e in assets["observed_events"]}
        # 框架正式名 → 实际事件名（匹配明细 + 恒等）
        ref_to_actual = {m["ref"]: m["actual"] for m in matches["matches"]}

        def actual_of(name):
            return ref_to_actual.get(name, name)

        # 1. 漏斗倒挂
        funnel_findings = []
        for fid in chain:
            for funnel in frameworks[fid]["tiers"].get("funnels", []):
                steps = funnel["steps"]
                series = []
                for step in steps:
                    actual = actual_of(step)
                    stat = observed.get(actual)
                    series.append({"step": step, "actual": actual, "event_count": stat["event_count"] if stat else None})
                present = [s for s in series if s["event_count"] is not None]
                inverted = []
                for earlier, later in zip(present, present[1:]):
                    if later["event_count"] > earlier["event_count"]:
                        inverted.append({"earlier": earlier, "later": later})
                funnel_findings.append({
                    "funnel_id": funnel["funnel_id"],
                    "name": funnel["name"],
                    "steps": series,
                    "inverted": bool(inverted),
                    "inversions": inverted,
                    "missing_steps": [s["step"] for s in series if s["event_count"] is None],
                })

        # 2. 人均次数异常（expected_frequency=once 且人均 > 2）
        frequency_findings = []
        for fid in chain:
            fw = frameworks[fid]
            for tier in ("base_events", "category_events", "advanced_events"):
                for entry in fw["tiers"].get(tier, []):
                    if entry.get("expected_frequency") != "once":
                        continue
                    actual = actual_of(entry["event_name"])
                    stat = observed.get(actual)
                    if not stat or not stat.get("user_count"):
                        continue
                    avg = stat["event_count"] / stat["user_count"]
                    if avg > 2:
                        frequency_findings.append({
                            "event_name": entry["event_name"],
                            "actual": actual,
                            "expected_frequency": "once",
                            "event_count": stat["event_count"],
                            "user_count": stat["user_count"],
                            "avg_per_user": round(avg, 2),
                            "note": "天然一次的事件人均触发明显大于 1，疑似重复上报",
                        })

        # 3. 来源结构矛盾（主导来源占比 ≥90% 且与 expected_source 相反）
        source_findings = []
        for fid in chain:
            fw = frameworks[fid]
            for tier in ("base_events", "category_events", "advanced_events"):
                for entry in fw["tiers"].get(tier, []):
                    expected = entry.get("expected_source")
                    if expected not in ("client", "server"):
                        continue
                    actual = actual_of(entry["event_name"])
                    stat = observed.get(actual)
                    if not stat or not stat.get("sources"):
                        continue
                    total = sum(s["event_count"] for s in stat["sources"])
                    if not total:
                        continue
                    shares = {}
                    for s in stat["sources"]:
                        side = side_of(s.get("data_source"), s.get("lib"))
                        shares[side] = shares.get(side, 0) + s["event_count"] / total
                    opposite = "server" if expected == "client" else "client"
                    if shares.get(opposite, 0) >= 0.9:
                        source_findings.append({
                            "event_name": entry["event_name"],
                            "actual": actual,
                            "expected_source": expected,
                            "observed_dominant": opposite,
                            "dominant_share": round(shares[opposite], 3),
                            "note": "预期上报端与实际主导来源相反，可能接错端并引发 ID 绑定问题",
                        })

        return {
            "funnel_inversions": funnel_findings,
            "frequency_anomalies": frequency_findings,
            "source_contradictions": source_findings,
            "anomaly_count": sum(1 for f in funnel_findings if f["inverted"]) + len(frequency_findings) + len(source_findings),
        }
    except KeyError as exc:
        raise ValueError(f"unknown framework or missing anomaly input: {exc}") from exc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True)
    parser.add_argument("--matches", required=True)
    parser.add_argument("--knowledge-dir", default=str(Path(__file__).resolve().parent.parent / "assets" / "knowledge"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        assets = load_json(args.assets, "assets")
        matches = load_json(args.matches, "matches")
        result = detect_anomalies(assets, matches, args.knowledge_dir)
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "anomaly_detection", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "SUCCESS", "checks": [{"check": "anomaly_detection", "status": "SUCCESS", "message": f"{result['anomaly_count']} structural anomalies"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
