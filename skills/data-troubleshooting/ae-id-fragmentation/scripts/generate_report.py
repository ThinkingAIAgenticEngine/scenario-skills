#!/usr/bin/env python3
"""生成经确认口径的 ID 割裂定位报告。"""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from report_i18n import MESSAGES

from build_queries import identifier, iso_timestamp, require, sequence_sql, table_reference
from validate_results import result_status, source_type, validate_results

PROBLEM_SERVER = MESSAGES["zh"]["server"]
PROBLEM_USER_PROPERTY = MESSAGES["zh"]["property"]
UNRESOLVED = MESSAGES["zh"]["unresolved"]


def sequence_name(account_id):
    # Keep simple account names readable without interpreting IDs as paths.
    account = str(account_id)
    if not re.fullmatch(r"[a-z0-9_-]{1,100}", account):
        account = "id." + hashlib.sha256(account.encode()).hexdigest()
    return account + ".sql"


def sequence_files(report):
    config = {**report["date_range"], "event_table": report["event_table"],
              "event_name_column": report["event_name_column"], "event_time_column": report["event_time_column"]}
    for item in report["findings"]:
        yield item["sequence_file"], sequence_sql(
            config, str(item["account_id"]), [str(row["distinct_id"]) for row in item["pairs"]]
        ) + "\n"


def is_missing_distinct(event):
    return event.get("distinct_id") is None or event.get("distinct_id") == ""


def md(value):
    if value is None or value == "":
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ")


def judge_scenario(timing, locale="zh"):
    t = MESSAGES[locale]
    """比较窗口内上报的事件时间。"""
    def observed(key):
        return iso_timestamp(timing[key], key) if timing[key] is not None else None
    did = observed("did_solo_first_time")
    aid = observed("aid_solo_first_time")
    together = observed("co_occur_first_time")
    if any(t and t > together for t in (did, aid)):
        return t["invalid_order"]
    if together in (did, aid):
        return t["tie"]
    if did and aid:
        if did < aid:
            return t["visitor_first"]
        if aid < did:
            return t["account_first"]
        return t["same_time"]
    if did:
        return t["visitor_only"]
    if aid:
        return t["account_only"]
    return t["neither"]


def build_report(data, locale="zh"):
    t = MESSAGES[locale]
    validate_results(data, require_causes=True)
    checks = {str(item["account_id"]): item for item in data.get("cause_checks", [])}
    skipped = data.get("server_audit_skip", False)
    status = result_status(data)
    insufficient = status == "INSUFFICIENT_DATA"
    findings = []
    excluded_accounts = []
    pairs_by_account = {}
    timing_by_pair = {}
    for timing in data.get("pair_timing", []):
        timing_by_pair[(str(timing["account_id"]), str(timing["distinct_id"]))] = timing
    for row in data["split_rows"]:
        pairs_by_account.setdefault(str(row["account_id"]), []).append(row)
    for acc in sorted(pairs_by_account):
        rows = pairs_by_account[acc]
        first = rows[0]
        check = checks[acc]
        events = check["events"]
        pair_scenarios = {
            str(row["distinct_id"]): judge_scenario(timing_by_pair[(acc, str(row["distinct_id"]))], locale)
            for row in rows
        }
        scenarios = sorted(set(pair_scenarios.values()))
        missing = [event for event in events if is_missing_distinct(event)]
        cause_events = [event for event in missing if source_type(event, data, historical=True) == "server"]
        reason = None
        if cause_events:
            problem_type = t["server"]
        elif check.get("property_evidence"):
            problem_type = t["property"]
        elif not events or any(source_type(event, data, historical=True) == "unknown" for event in missing):
            problem_type = t["unresolved"]
            reason = t["no_evidence"] if not events else t["unknown_source"]
        else:
            excluded_accounts.append({
                "account_id": first["account_id"],
                "acc_side_user_id": first["acc_side_user_id"],
                "reg_time": first["acc_side_reg_time"],
                "reason": t["client_only"] if missing else t["all_present"],
                "events": events,
                "pairs": rows,
            })
            continue
        findings.append({
            "account_id": first["account_id"],
            "acc_side_user_id": first["acc_side_user_id"],
            "reg_time": first["acc_side_reg_time"],
            "problem_types": [] if reason else [problem_type],
            "pending_reason": reason,
            "sequence_file": sequence_name(acc),
            "events": events,
            "property_evidence": check.get("property_evidence"),
            "problem_type": problem_type,
            "pairs": [{"distinct_id": row["distinct_id"], "dis_side_user_id": row["dis_side_user_id"], "scenario": pair_scenarios[str(row["distinct_id"])]} for row in rows],
            "scenarios": scenarios,
            "problem_events": sorted({event["event_name"] for event in cause_events}),
            "problem_libs": sorted({event.get("lib") or event["data_source"] for event in cause_events}),
            "device_ids": sorted({str(event.get("device_id")) for event in cause_events if event.get("device_id") not in (None, "")}),
            "evidence_event_count": len(cause_events),
        })
    pending = sum(item["problem_type"] == t["unresolved"] for item in findings)
    if findings:
        table_reference(data.get("event_table"))
        identifier(data.get("event_name_column"))
        identifier(data.get("event_time_column"))
    server_missing_count = sum(row["missing_event_count"] for row in data["server_missing_rows"])
    affected_devices = {str(row.get("device_id")) for row in data["server_missing_rows"] if row.get("device_id") not in (None, "")}
    has_event_cause = any(item["problem_type"] == t["server"] for item in findings)
    needs_distinct_fix = any(item["problem_type"] in {t["server"], t["property"]} for item in findings) or server_missing_count > 0
    remediation = []
    if has_event_cause:
        remediation.append(t["fix_events"])
    if needs_distinct_fix:
        remediation.extend([
            t["get_id"],
            t["send_id"],
            t["include_id"],
        ])
    if pending:
        remediation.append(t["pending"])
    if excluded_accounts:
        remediation.append(t["excluded"])
    if insufficient:
        remediation.append(t["retry"])
    if not remediation:
        remediation.append(t["no_fixes"])
    remediation.append(t["history"])
    binding = t["split"] if pairs_by_account else t["healthy"]
    if insufficient and not pairs_by_account:
        binding = t["insufficient"]
    summary = {
        "binding_message": binding,
        "confirmed_split_users": len(pairs_by_account),
        "confirmed_split_pairs": len(data["split_rows"]),
        "server_event_causes": sum(item["problem_type"] == t["server"] for item in findings),
        "user_property_causes": sum(item["problem_type"] == t["property"] for item in findings),
        "client_excluded_users": len(excluded_accounts),
        "client_excluded_pairs": sum(len(pairs_by_account[str(item["account_id"])]) for item in excluded_accounts),
        "unresolved_users": pending,
        "server_audit_skip": skipped,
        "server_missing_event_count": None if skipped else server_missing_count,
        "affected_device_count": None if skipped or data.get("device_id_column") is None else len(affected_devices),
        "detail_rows_shown": sum(min(5, count) for count in Counter(
            ", ".join(item["problem_events"]) or item["problem_type"] for item in findings
        ).values()),
    }
    check_mode = data.get("check_mode", "initial")
    fix_time = data.get("fix_time")
    verification = [
        t["skip"] if skipped else t["audit"],
        t["history_check"],
    ]
    if check_mode == "recheck":
        summary["post_fix_account_events"] = data["post_fix_account_events"]
        verification.insert(1, t["no_coverage"] if insufficient else
                            t["recheck"].format(fix_time, len(pairs_by_account)))
    else:
        verification.insert(1, t["verify"])
    return {
        "status": status,
        "project_id": data["project_id"],
        "date_range": {"start_date": data["start_date"], "end_date": data["end_date"]},
        "check_mode": check_mode,
        "fix_time": fix_time,
        "summary": summary,
        "findings": findings,
        "excluded_accounts": excluded_accounts,
        "server_missing_rows": data["server_missing_rows"],
        "event_table": data.get("event_table") or "",
        "event_name_column": data.get("event_name_column") or "$part_event",
        "event_time_column": data.get("event_time_column") or "#event_time",
        "remediation": remediation,
        "verification": verification,
    }


def render_markdown(report, locale="zh"):
    t = MESSAGES[locale]
    sep = "、" if locale in ("zh", "ja") else ", "
    s = report["summary"]
    lines = [
        t["title"],
        "",
        t["summary"],
        "",
        t["window"].format(s['binding_message'], report['date_range']['start_date'], report['date_range']['end_date']),
        t["totals"].format(s['confirmed_split_users'], s['confirmed_split_pairs']),
        t["causes"].format(s['server_event_causes'], s['user_property_causes']),
    ]
    if s["unresolved_users"]:
        lines.append(t["unresolved_total"].format(s['unresolved_users']))
    if s["server_audit_skip"]:
        lines.append(t["skip_window"])
    else:
        devices = s["affected_device_count"]
        device_text = t["no_device"] if devices is None else t["devices"].format(devices)
        lines.append(t["gaps"].format(s['server_missing_event_count'], device_text))
    if s.get("client_excluded_users"):
        lines.append(t["excluded_total"].format(s['client_excluded_users'], s['client_excluded_pairs']))
    if report["check_mode"] == "recheck":
        lines.append(t["scope"].format(report['fix_time'], s['post_fix_account_events']))
        if not s["server_audit_skip"]:
            lines.append(t["audit_scope"].format(report['fix_time']))
    if report["status"] == "EMPTY" and s["server_missing_event_count"]:
        lines.append(t["risk"])
    lines.extend(["", t["details"], ""])
    if not report["findings"]:
        lines.append(t["all_excluded"] if s["confirmed_split_users"]
                     else s["binding_message"] + ("。" if locale in ("zh", "ja") else "."))
    else:
        groups = {}
        for item in report["findings"]:
            key = ", ".join(item["problem_events"]) or item["problem_type"]
            groups.setdefault(key, []).append(item)
        lines.append(
            t["detail_note"].format(len(report['findings']))
        )
        for key in sorted(groups, key=lambda k: (-len(groups[k]), k)):
            members = groups[key]
            lines.extend([
                "",
                t["group"].format(md(key), len(members)),
                "",
                t["columns"],
                "|---|---|---|---|---|---|---|---|",
            ])
            members_sorted = sorted(members, key=lambda item: (0 if any(s in (t["visitor_first"], t["visitor_only"]) for s in item["scenarios"]) else 1, str(item["account_id"])))
            for item in members_sorted[:5]:
                lib_display = ", ".join(item["problem_libs"]) or "—"
                if len(item.get("scenarios") or []) > 1:
                    pairs_display = sep.join(f"{pair['distinct_id']}（{pair['dis_side_user_id']}，{pair.get('scenario') or t['unknown']}）" for pair in item["pairs"])
                else:
                    pairs_display = sep.join(f"{pair['distinct_id']}（{pair['dis_side_user_id']}）" for pair in item["pairs"])
                events_display = ", ".join(item["problem_events"]) or item["pending_reason"] or t["write"]
                scenarios_display = sep.join(item.get("scenarios") or []) or t["unknown"]
                lines.append(
                    f"| {md(item['account_id'])} | {md(item['acc_side_user_id'])} | {md(item['reg_time'])} | {md(pairs_display)} | {item['problem_type']} | {md(events_display)} | {md(scenarios_display)} | {md(lib_display)} |"
                )
            if len(members) > 5:
                lines.extend(["", t["overflow"].format(len(members) - 5)])
    lines.extend(["", t["audit_title"], ""])
    if s["server_audit_skip"]:
        lines.append(t["skip"])
    elif not report["server_missing_rows"]:
        lines.append(t["no_gaps"])
    else:
        lines.extend([
            t["audit_cols"],
            "|---|---|---|---|---:|---|---|---|",
        ])
        for row in report["server_missing_rows"]:
            lines.append(f"| {md(row['event_name'])} | {md(row.get('lib'))} | {md(row.get('data_source'))} | {md(row.get('device_id'))} | {row['missing_event_count']} | {md(row.get('example_account_id'))} | {md(row.get('first_missing_time'))} | {md(row.get('last_missing_time'))} |")
    lines.extend(["", t["remediation"], ""])
    lines.extend(f"{index}. {text}" for index, text in enumerate(report["remediation"], 1))
    lines.extend(["", t["verification"], ""])
    lines.extend(f"- {text}" for text in report["verification"])
    lines.extend(["", t["sequence"], ""])
    if report["findings"]:
        lines.extend([
            t["sql"],
            t["limit"],
            "", "```sql", next(sequence_files(report))[1].rstrip(), "```", "",
        ])
    else:
        lines.append(t["no_sql"])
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
        sequences = md_path.parent / "sequences"
        if report["findings"]:
            sequences.mkdir(exist_ok=True)
            require(not sequences.is_symlink(), "sequences must be a local directory")
            for name, sql in sequence_files(report):
                target = sequences / name
                require(not target.is_symlink(), "sequence output must be a regular file")
                target.write_text(sql, encoding="utf-8")
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_path.write_text(markdown, encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "report_generation", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": report["status"], "checks": [{"check": "report_generation", "status": "SUCCESS", "message": f"{report['summary']['detail_rows_shown']} detail rows written"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
