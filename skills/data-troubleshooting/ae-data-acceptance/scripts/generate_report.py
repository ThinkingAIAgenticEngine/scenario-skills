#!/usr/bin/env python3
"""Build the prioritized acceptance report from the finalized contract."""
import argparse
import json
from pathlib import Path

from report_i18n import MESSAGES


def require(condition, message):
    if not condition:
        raise ValueError(message)


def md(value):
    if value is None or value == "":
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ")


def md_blank(value):
    """Display name column: keep blanks empty (no dash), still escape newlines and pipes."""
    return (value or "").replace("|", "\\|").replace("\n", " ")


def display_event(event):
    name = event["event_name"]
    display = event.get("display_name") or ""
    return f"{name}({display})" if display else name


def display_prop(prop):
    name = prop["prop_name"]
    display = prop.get("display_name") or ""
    return f"{name}（{display}）" if display else name


def join_events(events):
    return ", ".join(display_event(event) for event in events)


def type_difference(facts, locale="zh"):
    t = MESSAGES[locale]
    diff = t["types"].format(facts['plan_type'], facts['report_type'])
    if facts.get("null_rate") is not None:
        diff += t["null_rate"].format(facts['null_rate'])
    return diff


def date_part(value):
    return str(value).split(" ")[0] if value else None


def empty_check_text(task, locale="zh"):
    t = MESSAGES[locale]
    if task is None:
        return ""
    return t["empty_null"] if task.get("has_empty_check") else t["empty_value"]


def build_report(data, locale="zh"):
    t = MESSAGES[locale]
    sep = "、" if locale in ("zh", "ja") else ", "
    from validate_results import validate_results
    validate_results(data, stage="complete")
    need = data["need_fix"]
    # Only the explicit empty-query marker is translatable. Never rewrite observed values.
    need = {**need, "unplanned_events": [
        {**event, "evidence": t["no_rows"]} if event["evidence"].strip() in ("NO_ROWS", MESSAGES["zh"]["no_rows"]) else event
        for event in need["unplanned_events"]
    ]}
    suggest = data["suggest_fix"]
    optional = data["optional_fix"]
    need_count = len(need["unplanned_events"]) + len(need["unplanned_props"])
    suggest_count = len(suggest["type_mismatch_props"])
    optional_count = len(optional["null_rate_props"]) + len(optional["unreported_events"]) + len(optional["unreported_props"])
    if not (need_count or suggest_count or optional_count):
        for task in (data.get("event_task"), data.get("user_task")):
            if task:
                stats = task["stats"]
                require(not (stats.get("abnormal") or stats.get("unreported")), "missing anomaly details")

    need_objects = [display_event(e) for e in need["unplanned_events"]] + [display_prop(p) for p in need["unplanned_props"]]
    optional_parts = []
    if optional["null_rate_props"]:
        optional_parts.append(t["null_count"].format(len(optional['null_rate_props'])))
    if optional["unreported_events"]:
        optional_parts.append(t["missing_events"].format(len(optional['unreported_events'])))
    user_missing = [p for p in optional["unreported_props"] if p["scope"] == "user"]
    event_missing = [p for p in optional["unreported_props"] if p["scope"] == "event"]
    if user_missing:
        optional_parts.append(t["missing_users"].format(len(user_missing)))
    if event_missing:
        optional_parts.append(t["missing_props"].format(len(event_missing)))
    overview = [
        {
            "level": t["required"],
            "count": need_count,
            "objects": sep.join(need_objects) if need_objects else t["none"],
            "conclusion": t["unplanned"],
        },
        {
            "level": t["recommended"],
            "count": suggest_count,
            "objects": sep.join(display_prop(p) for p in suggest["type_mismatch_props"]) if suggest_count else t["none"],
            "conclusion": t["type_action"],
        },
        {
            "level": t["optional"],
            "count": optional_count,
            "objects": sep.join(optional_parts) if optional_parts else t["none"],
            "conclusion": t["optional_summary"],
        },
    ]
    return {
        "status": "EMPTY" if not (need_count or suggest_count or optional_count) else "SUCCESS",
        "project_id": data["project_id"],
        "project_name": data.get("project_name") or "",
        "event_task": data.get("event_task"),
        "user_task": data.get("user_task"),
        "overview": overview,
        "need_fix": need,
        "suggest_fix": suggest,
        "optional_fix": optional,
    }


def render_task_row(label, task, stats_kind, locale="zh"):
    t = MESSAGES[locale]
    if task is None:
        return t["not_checked"].format(label)
    if task.get("filtered"):
        label += t["filtered"]
    if task["stats"].get("no_data"):
        return t["no_data"].format(label, task['uuid'])
    if stats_kind == "event":
        window = f"{task['start_time']}～{task['end_time']}" if task.get("start_time") and task.get("end_time") else t["no_window"]
        stats = task["stats"]
        stat_text = t["event_stats"].format(stats['total'], stats.get('success', 0), stats.get('abnormal', 0), stats.get('unreported', 0))
    else:
        window = t["no_window"] if not (task.get("start_time") and task.get("end_time")) else f"{task['start_time']}～{task['end_time']}"
        stats = task["stats"]
        stat_text = t["user_stats"].format(stats['total'], stats.get('success', 0), stats.get('abnormal', 0))
    rules = t["rules"].format(window, task.get('threshold', 100), empty_check_text(task, locale))
    return f"| {label} | {rules} | {task['uuid']} | {stat_text} |"


def render_markdown(report, locale="zh"):
    t = MESSAGES[locale]
    sep = "、" if locale in ("zh", "ja") else ", "
    event_task = report.get("event_task")
    title_name = report["project_name"] or t["project"].format(report['project_id'])
    if event_task and event_task.get("start_time") and event_task.get("end_time"):
        window = f"（{date_part(event_task['start_time'])}～{date_part(event_task['end_time'])}）"
    else:
        window = ""
    need = report["need_fix"]
    suggest = report["suggest_fix"]
    optional = report["optional_fix"]
    overview = report["overview"]
    total = sum(row["count"] for row in overview)

    lines = [
        t["title"].format(title_name, window),
        "",
        t["intro"],
        "",
        t["overview"],
        "",
        t["overview_cols"],
        "|---|---|---|---|",
    ]
    for row in overview:
        lines.append(t["overview_row"].format(row['level'], row['count'], md(row['objects']), row['conclusion']))
    if total == 0:
        lines.append("")
        tasks = [t for t in (event_task, report.get("user_task")) if t]
        comparable = [t for t in tasks if t["stats"]["total"] and not t["stats"].get("no_data")]
        if not comparable:
            lines.append(t["inconclusive"])
        elif len(comparable) < len(tasks):
            lines.append(t["partial"])
        elif len(tasks) < 2:
            lines.append(t["passed_scope"])
        else:
            lines.append(t["passed"])
    else:
        lines.append("")
        lines.append(t["guide"])

    if need["unplanned_events"] or need["unplanned_props"]:
        lines += [
            "",
            t["required_title"].format(overview[0]['count']),
            "",
            t["required_note"],
        ]
        if need["unplanned_events"]:
            lines += [
                "",
                t["events_title"].format(len(need['unplanned_events'])),
                "",
                t["display_note"],
                "",
                t["event_cols"],
                "|---|---|---|---|---|",
            ]
            for event in need["unplanned_events"]:
                action = event.get("action_hint") or t["event_action"]
                lines.append(t["event_row"].format(md(event['event_name']), md_blank(event.get('display_name')), md(event['evidence']), md(action)))
        if need["unplanned_props"]:
            lines += [
                "",
                t["props_title"].format(len(need['unplanned_props'])),
                "",
                t["prop_cols"],
                "|---|---|---|---|",
            ]
            for prop in need["unplanned_props"]:
                scope_text = t["user_unplanned"] if prop["scope"] == "user" else t["event_unplanned"].format(join_events(prop['events']))
                action = prop.get("action_hint") or t["property_action"]
                lines.append(t["prop_row"].format(md(display_prop(prop)), scope_text, prop['error_type'], md(action)))

    if suggest["type_mismatch_props"]:
        lines += [
            "",
            t["recommended_title"].format(overview[1]['count']),
            "",
            "",
            t["type_cols"],
            "|---|---|---|---|",
        ]
        for prop in suggest["type_mismatch_props"]:
            if prop["scope"] == "user":
                scope_text = t["user"]
            else:
                scope_text = t["events"].format(len(prop['events']), join_events(prop['events']))
            if "plan_type" in prop:
                diff = type_difference(prop, locale)
            else:
                diff = sep.join(f"{display_event(e)}（{type_difference(e['facts'], locale)}）" for e in prop["events"])
            action = prop.get("action_hint") or t["type_action"]
            lines.append(f"| {md(display_prop(prop))} | {md(scope_text)} | {md(diff)} | {md(action)} |")
        lines += ["", t["historical"], "", t["testing"]]

    optional_rows_exist = optional["null_rate_props"] or optional["unreported_events"] or optional["unreported_props"]
    if optional_rows_exist:
        lines += ["", t["optional_title"].format(overview[2]['count'])]
        if optional["null_rate_props"]:
            lines += [
                "",
                t["null_title"].format(len(optional['null_rate_props'])),
                "",
                t["null_note"],
                "",
                t["null_cols"],
                "|---|---|---|",
            ]
            all_full = all(prop.get("null_rate") == 100 for prop in optional["null_rate_props"])
            for prop in optional["null_rate_props"]:
                name = display_prop(prop)
                events = join_events(prop["events"])
                if "null_rate" not in prop:
                    events = ", ".join(t["event_rate"].format(display_event(e), e['facts']['null_rate']) for e in prop["events"])
                elif not all_full:
                    name += t["rate_suffix"].format(prop['null_rate'])
                action = prop.get("action_hint") or t["optional_action"]
                lines.append(f"| {md(name)} | {md(events)} | {md(action)} |")
            if all_full:
                lines += ["", t["all_null"]]
        if optional["unreported_events"]:
            lines += [
                "",
                t["unsent_events"].format(len(optional['unreported_events'])),
                "",
                t["unsent_note"],
                "",
                t["unsent_cols"],
                "|---|---|---|",
            ]
            categorized = [e for e in optional["unreported_events"] if e.get("category")]
            if categorized:
                for category, label in (("test", t["test"]), ("business", t["business"])):
                    group = [e for e in optional["unreported_events"] if e.get("category") == category]
                    if group:
                        lines.append(t["group"].format(label, len(group), md(join_events(group)), t["check_event"]))
                uncategorized = [e for e in optional["unreported_events"] if not e.get("category")]
                if uncategorized:
                    lines.append(t["uncategorized"].format(len(uncategorized), md(join_events(uncategorized)), t["check_event"]))
            else:
                lines.append(t["all_events"].format(len(optional['unreported_events']), md(join_events(optional['unreported_events'])), t["check_event"]))
        if optional["unreported_props"]:
            lines += [
                "",
                t["unsent_props"].format(len(optional['unreported_props'])),
                "",
                t["unsent_prop_cols"],
                "|---|---|---|",
            ]
            for prop in optional["unreported_props"]:
                if prop["scope"] == "user":
                    state = t["unsent_user"]
                else:
                    state = t["unsent_event"].format(join_events(prop['events']))
                action = prop.get("action_hint") or t["check_property"]
                lines.append(f"| {md(display_prop(prop))} | {md(state)} | {md(action)} |")

    lines += [
        "",
        t["appendix"],
        "",
        t["appendix_cols"],
        "|---|---|---|---|",
        render_task_row(t["event_data"], report.get("event_task"), "event", locale),
        render_task_row(t["user"], report.get("user_task"), "user", locale),
        "",
    ]
    if need["unplanned_events"]:
        evidence_notes = sep.join(f"{display_event(e)}：{e['evidence']}" for e in need["unplanned_events"])
        lines += [t["sources"].format(evidence_notes), ""]
    lines += [
        t["readonly"],
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-md", required=True)
    parser.add_argument("--locale", choices=MESSAGES, default="zh")
    args = parser.parse_args()
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            data = json.load(handle)
        report = build_report(data, args.locale)
        markdown = render_markdown(report, args.locale)
        json_path = Path(args.output_json)
        md_path = Path(args.output_md)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_path.write_text(markdown, encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "report_generation", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": report["status"], "checks": [{"check": "report_generation", "status": "SUCCESS", "message": "report written"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
