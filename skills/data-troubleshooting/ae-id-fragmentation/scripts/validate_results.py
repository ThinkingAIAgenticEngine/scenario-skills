#!/usr/bin/env python3
"""校验归一化查询结果，区分候选阶段与完整定位阶段。"""
import argparse
import json
from pathlib import Path

from build_queries import iso_date, iso_timestamp, require, server_sources, validate_sources


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def id_value(value, field):
    require(nonempty(value) or type(value) is int, f"{field} must be a non-empty string or integer")
    return str(value)


def source_type(row, data, historical=False):
    lib = row.get("lib")
    if (row.get("data_source") in server_sources(data) or lib in data["server_lib_values"]
            or (historical and lib in data.get("historical_server_lib_values", []))):
        require(lib not in data.get("client_lib_values", []), "conflicting client library and server source")
        return "server"
    if lib in data.get("client_lib_values", []):
        return "client"
    return "unknown"


def validate_timing(timings, pairs, start, end):
    require(isinstance(timings, list), "pair_timing must be a list")
    seen = set()
    for timing in timings:
        require(isinstance(timing, dict), "invalid timing row")
        key = (id_value(timing.get("account_id"), "account_id"),
               id_value(timing.get("distinct_id"), "distinct_id"))
        require(key not in seen, "duplicate timing pair")
        seen.add(key)
        for field in ("did_solo_first_time", "aid_solo_first_time", "co_occur_first_time"):
            require(field in timing, f"missing timing field {field}")
            if timing[field] is not None or field == "co_occur_first_time":
                observed = iso_timestamp(timing[field], field)
                require(start <= observed.date() <= end, f"{field} outside the query window")
    require(seen == pairs, "pair_timing must match the confirmed split pairs")


def validate_checks(checks, accounts, complete):
    require(isinstance(checks, list), "cause_checks must be a list")
    seen = set()
    for check in checks:
        require(isinstance(check, dict), "invalid cause check")
        account = id_value(check.get("account_id"), "cause_check.account_id")
        require(account in accounts and account not in seen, "unexpected or duplicate account in cause checks")
        seen.add(account)
        user, registered = accounts[account]
        events = check.get("events")
        require(isinstance(events, list), "cause_check.events must be a list")
        for event in events:
            require(isinstance(event, dict) and nonempty(event.get("event_name")), "invalid reg_time event")
            require(iso_timestamp(event.get("event_time"), "event_time") == registered,
                    "event_time must match account-side reg_time")
            require("distinct_id" in event and "lib" in event, "preserve distinct_id and lib, including nulls")
            require(id_value(event.get("account_id"), "event account_id") == account
                    and id_value(event.get("user_id"), "event user_id") == user,
                    "cause event belongs to a different account or user")
        evidence = check.get("property_evidence")
        if evidence is not None:
            require(isinstance(evidence, dict) and nonempty(evidence.get("source")),
                    "property_evidence requires a verified source reference")
            require(id_value(evidence.get("account_id"), "property account_id") == account
                    and id_value(evidence.get("user_id"), "property user_id") == user
                    and iso_timestamp(evidence.get("write_time"), "write_time") == registered,
                    "property evidence must match account, user and reg_time")
            require("distinct_id" in evidence and evidence["distinct_id"] in (None, ""),
                    "property evidence must explicitly show the missing distinct_id")
    if complete:
        require(seen == set(accounts), "every split account must have one cause check")


def validate_audit(data, start, end, fix):
    # Use precisely the dimensions in server_audit_sql, including NULL groups.
    def group(row):
        device = row.get("device_id") if data.get("device_id_column") else None
        key = (row["event_name"], row.get("lib"), row.get("data_source"), device)
        require(all(v is None or type(v) in (str, int) for v in key), "invalid audit dimension")
        return key

    groups = {}
    for row in data["server_missing_rows"]:
        require(isinstance(row, dict) and nonempty(row.get("event_name"))
                and source_type(row, data) == "server", "invalid or unconfirmed server missing row")
        key = group(row)
        require(key not in groups, "duplicate server audit group")
        count = row.get("missing_event_count")
        require(type(count) is int and count > 0, "missing_event_count must be positive")
        first = iso_timestamp(row.get("first_missing_time"), "first_missing_time")
        last = iso_timestamp(row.get("last_missing_time"), "last_missing_time")
        require(start <= first.date() and first <= last and last.date() <= end,
                "server audit timestamps outside the query window or out of order")
        require(fix is None or first > fix, "recheck requires server events strictly after fix_time")
        groups[key] = (first, last, count)

    # A historical lookup may legitimately fall outside the audited window.
    for check in data.get("cause_checks", []):
        for event in check["events"]:
            observed = iso_timestamp(event["event_time"], "event_time")
            if not start <= observed.date() <= end or (fix and observed <= fix):
                continue
            if source_type(event, data, historical=True) != "server":
                continue
            require(not data.get("server_audit_skip"), "in-window server event contradicts skipped audit")
            if event["distinct_id"] in (None, ""):
                key = group(event)
                require(key in groups, "in-window server cause missing from audit")
                first, last, remaining = groups[key]
                require(first <= observed <= last and remaining > 0, "server cause contradicts audit times or count")
                groups[key] = (first, last, remaining - 1)


def result_status(data):
    if data.get("check_mode") == "recheck" and data["post_fix_account_events"] == 0:
        return "INSUFFICIENT_DATA"
    return "SUCCESS" if data["split_rows"] else "EMPTY"


def validate_results(data, require_causes=True):
    require(isinstance(data, dict), "results must be a JSON object")
    id_value(data.get("project_id"), "project_id")
    start = iso_date(data.get("start_date"), "start_date")
    end = iso_date(data.get("end_date"), "end_date")
    require(start <= end, "invalid date range")
    mode = data.get("check_mode", "initial")
    require(mode in ("initial", "recheck"), "check_mode must be initial or recheck")
    fix = iso_timestamp(data.get("fix_time"), "fix_time") if mode == "recheck" else None
    require(fix is None or fix.date() <= end, "recheck window ends before fix_time")
    if fix is not None:
        coverage = data.get("post_fix_account_events")
        require(type(coverage) is int and coverage >= 0, "recheck requires post_fix_account_events from coverage SQL")
    validate_sources(data)
    require(isinstance(data.get("split_rows"), list), "split_rows must be a list")
    require(isinstance(data.get("server_missing_rows"), list), "server_missing_rows must be a list")
    require(not data.get("server_audit_skip") or not data["server_missing_rows"],
            "a skipped audit cannot contain server missing rows")
    accounts, pairs = {}, set()
    for row in data["split_rows"]:
        require(isinstance(row, dict), "invalid split row")
        acc, did, uid, other_uid = (id_value(row.get(k), k) for k in
                                    ("account_id", "distinct_id", "acc_side_user_id", "dis_side_user_id"))
        require(uid != other_uid, "account and visitor must have different user IDs")
        registered = iso_timestamp(row.get("acc_side_reg_time"), "acc_side_reg_time")
        require(fix is None or registered > fix, "recheck requires reg_time strictly after fix_time")
        require(accounts.setdefault(acc, (uid, registered)) == (uid, registered),
                "conflicting account-side user or reg_time")
        require((acc, did) not in pairs, "duplicate split pair")
        pairs.add((acc, did))
    validate_checks(data.get("cause_checks", []), accounts, require_causes)
    validate_audit(data, start, end, fix)
    if require_causes:
        validate_timing(data.get("pair_timing", []), pairs, start, end)
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("--stage", choices=["candidates", "complete"], default="complete")
    args = parser.parse_args()
    try:
        with Path(args.input).open(encoding="utf-8") as handle:
            data = json.load(handle)
        validate_results(data, require_causes=args.stage == "complete")
        count = len(data["split_rows"])
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"status": "FATAL", "checks": [{"check": "result_contract", "status": "FATAL", "message": str(exc)}]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": result_status(data), "checks": [{"check": "result_contract", "status": "SUCCESS", "message": f"{count} candidate pairs before attribution"}]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
