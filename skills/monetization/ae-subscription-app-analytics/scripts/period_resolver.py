#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Resolve expiry locally or generate a Trino CASE using the same C9 rules.

Use --conventions with the confirmed conventions.json or "-" to read the
preliminary JSON from stdin during the feasibility check. Both modes accept
the same C9 options. Batch event inputs use sku, event_time, type and period.
"""

import argparse
import calendar
import json
import re
import sys
from datetime import datetime, timedelta
from typing import NamedTuple, Optional

NATURAL_UNITS = ("week", "month", "quarter", "year")
KEYWORD_TO_UNIT = {**dict(zip(NATURAL_UNITS, NATURAL_UNITS)), "annual": "year"}
LEGACY_TRIAL_VALUES = ("try", "trial", "free_trial")
LEGACY_TRIAL_SKU_KEYWORDS = ("try", "trial")


class PeriodRule(NamedTuple):
    field: str
    match: str
    value: str
    unit: str
    amount: Optional[int]
    reason: str
    is_trial: bool = False


def add_period(moment, unit, amount):
    """Clamp calendar periods to the last day of the destination month."""
    if unit == "day":
        return moment + timedelta(days=amount)
    if unit == "week":
        return moment + timedelta(weeks=amount)

    months = {"month": 1, "quarter": 3, "year": 12}[unit]
    year, month = divmod(moment.year * 12 + moment.month - 1 + months * amount, 12)
    month += 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def parse_time(text):
    if isinstance(text, str):
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
    raise ValueError("无法解析时间：{}".format(text))


def normalized(value):
    return "" if value is None else str(value).strip().lower()


def positive_integer(value):
    return type(value) is int and value > 0


def confirmed_map(conventions, key, default=None):
    values = conventions.get(key, default)
    if not isinstance(values, dict) or not values or any(
        not isinstance(name, str) or not name.strip() or unit not in NATURAL_UNITS
        for name, unit in values.items()
    ):
        raise ValueError("{} 必须是非空映射，周期取值为 {}".format(key, " / ".join(NATURAL_UNITS)))
    return values


def build_period_rules(conventions, *, legacy_keyword_fallback=False):
    """Compile ordered predicates once, so local and SQL evaluation use the same policy."""
    if not isinstance(conventions, dict):
        raise ValueError("口径必须是 JSON 对象")

    rules = []
    trial_days = conventions.get("C9_trial_days")
    if trial_days is not None and not positive_integer(trial_days):
        raise ValueError("C9_trial_days 必须是正整数")
    trial_reason = "试用期固定 {} 天".format(trial_days) if trial_days else "试用期天数缺失，无法解析"
    trial_markers = (
        ("C9_trial_values", "type", "normalized", LEGACY_TRIAL_VALUES),
        ("C9_trial_sku_keywords", "sku", "contains", LEGACY_TRIAL_SKU_KEYWORDS),
    )
    legacy_markers = all(key not in conventions for key, *_ in trial_markers)
    for key, field, match, legacy_values in trial_markers:
        values = conventions.get(key, legacy_values if legacy_markers else [])
        if not isinstance(values, (list, tuple)) or any(
            not isinstance(value, str) or not value.strip() for value in values
        ):
            raise ValueError("{} 必须是由非空字符串组成的数组".format(key))
        rules.extend(
            PeriodRule(field, match, normalized(value), "day", trial_days, trial_reason, True)
            for value in values
        )

    source = conventions.get("C9_period_source")
    if source == "explicit_field":
        field_map = confirmed_map(conventions, "C9_period_field_map", dict(zip(NATURAL_UNITS, NATURAL_UNITS)))
        if len({normalized(value) for value in field_map}) != len(field_map):
            raise ValueError("C9_period_field_map 含大小写或空白归一后重复的取值")
        rules.extend(
            PeriodRule("period", "normalized", normalized(value), unit, 1, "事件周期字段 -> 自然" + unit)
            for value, unit in field_map.items()
        )
    elif source == "user_specified":
        period_map = confirmed_map(conventions, "C9_period_map")
        rules.extend(
            PeriodRule("sku", "exact", sku, unit, 1, "业务方指定（精确匹配） -> 自然" + unit)
            for sku, unit in period_map.items() if sku != "*"
        )
        if "*" in period_map:
            unit = period_map["*"]
            rules.append(PeriodRule("sku", "all", "", unit, 1, "业务方指定（全局默认） -> 自然" + unit))
        elif legacy_keyword_fallback:
            rules.extend(keyword_rules(conventions))
    elif source == "sku_keyword":
        rules.extend(keyword_rules(conventions))
    elif source == "fixed_days":
        fixed_days = conventions.get("C9_fixed_days")
        if not isinstance(fixed_days, dict) or not fixed_days or any(
            unit not in NATURAL_UNITS or not positive_integer(days) for unit, days in fixed_days.items()
        ):
            raise ValueError("C9_fixed_days 必须是自然周期到正整数天数的非空映射")
        rules.extend(keyword_rules(conventions, fixed_days))
    else:
        raise ValueError("不支持的 C9_period_source：{}".format(source))
    return rules


def keyword_rules(conventions, fixed_days=None):
    keywords = confirmed_map(conventions, "C9_period_keyword_map", KEYWORD_TO_UNIT)
    if len({normalized(keyword) for keyword in keywords}) != len(keywords):
        raise ValueError("C9_period_keyword_map 含大小写或空白归一后重复的关键词")
    for keyword, unit in keywords.items():
        if fixed_days is None:
            yield PeriodRule("sku", "contains", normalized(keyword), unit, 1,
                             "商品标识关键词 {} -> 自然{}".format(keyword, unit))
        else:
            days = fixed_days.get(unit)
            reason = "固定 {} 天（可能产生月末偏差）".format(days) if days else "缺少 {} 的固定天数".format(unit)
            yield PeriodRule("sku", "contains", normalized(keyword), "day", days, reason)


def matching_rule(event, rules):
    for rule in rules:
        value = event.get(rule.field)
        if (rule.match == "all"
                or rule.match == "exact" and value is not None and str(value) == rule.value
                or rule.match == "normalized" and normalized(value) == rule.value
                or rule.match == "contains" and rule.value in normalized(value)):
            return rule
    return None


def expiry(event_time, rule):
    if rule is None:
        return None, "无法按已确认口径解析周期"
    if rule.amount is None:
        return None, rule.reason
    return add_period(parse_time(event_time), rule.unit, rule.amount), rule.reason


def legacy_conventions(trial_days, user_map, trial_value=None):
    return {
        "C9_period_source": "user_specified" if user_map else "sku_keyword",
        "C9_period_map": user_map,
        "C9_trial_values": (trial_value,) if trial_value is not None else LEGACY_TRIAL_VALUES,
        "C9_trial_sku_keywords": LEGACY_TRIAL_SKU_KEYWORDS,
        "C9_trial_days": trial_days,
    }


def resolve_expire_time(sku, event_time_text, event_type, trial_days, user_map=None):
    """Resolve one event with the standalone helper's legacy flags."""
    rules = build_period_rules(legacy_conventions(trial_days, user_map), legacy_keyword_fallback=True)
    rule = matching_rule({"sku": sku, "type": event_type}, rules)
    return expiry(event_time_text, rule)


def sql_literal(value):
    return "'" + value.replace("'", "''") + "'"


def sql_case(rules, *, time_column, type_column, sku_column, period_column):
    columns = {"type": type_column, "sku": sku_column, "period": period_column}
    for column in (time_column, *columns.values()):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?", column):
            raise ValueError("请使用查询中已确认的简单列别名：{}".format(column))

    lines = ["CASE"]
    for rule in rules:
        if rule.match == "all":
            condition = "TRUE"
        else:
            column = "CAST({} AS varchar)".format(columns[rule.field])
            literal = sql_literal(rule.value)
            if rule.match == "exact":
                condition = "{} = {}".format(column, literal)
            else:
                column = "lower(trim(coalesce({}, '')))".format(column)
                if rule.match == "contains":
                    condition = "strpos({}, {}) > 0".format(column, literal)
                else:
                    condition = "{} = {}".format(column, literal)

        result = "NULL" if rule.amount is None else "date_add('{}', {}, {})".format(rule.unit, rule.amount, time_column)
        lines.append("    WHEN {} THEN {}".format(condition, result))

    lines.extend(["    ELSE NULL", "END AS expire_time"])
    return "\n".join(lines)


def generate_sql_case(time_column, type_column, trial_value, trial_days,
                      user_map=None, sku_column="sku"):
    """Generate the Trino CASE with the standalone helper's legacy flags."""
    rules = build_period_rules(
        legacy_conventions(trial_days, user_map, trial_value),
        legacy_keyword_fallback=True,
    )
    return sql_case(rules, time_column=time_column, type_column=type_column,
                    sku_column=sku_column, period_column="period")


def main():
    parser = argparse.ArgumentParser(description="自然周期解析 / SQL CASE 生成")
    parser.add_argument("--mode", required=True, choices=["resolve", "gen-case"])
    parser.add_argument("--conventions", help="已确认口径 JSON 文件，或用 - 从标准输入读取")
    parser.add_argument("--sku")
    parser.add_argument("--event-time")
    parser.add_argument("--type")
    parser.add_argument("--period", help="独立周期字段原始值（单条解析）")
    parser.add_argument("--trial-days", type=int)
    parser.add_argument("--input")
    parser.add_argument("--output")
    parser.add_argument("--time-column", default="event_time")
    parser.add_argument("--type-column", default="sub_state")
    parser.add_argument("--trial-value")
    parser.add_argument("--user-map", help="独立使用时的商品→自然周期映射 JSON 文件")
    parser.add_argument("--sku-column", default="sku")
    parser.add_argument("--period-column", default="period")
    args = parser.parse_args()

    try:
        if args.conventions:
            if any(value is not None for value in (args.trial_days, args.trial_value, args.user_map)):
                parser.error("--conventions 与独立运行口径参数不能同时使用")
            if args.conventions == "-":
                conventions = json.load(sys.stdin)
            else:
                with open(args.conventions, "r", encoding="utf-8") as handle:
                    conventions = json.load(handle)
            rules = build_period_rules(conventions)
        else:
            user_map = None
            if args.user_map:
                with open(args.user_map, "r", encoding="utf-8") as handle:
                    user_map = json.load(handle)
            rules = build_period_rules(
                legacy_conventions(args.trial_days, user_map, args.trial_value),
                legacy_keyword_fallback=True,
            )

        if args.mode == "gen-case":
            print(sql_case(rules, time_column=args.time_column, type_column=args.type_column,
                           sku_column=args.sku_column, period_column=args.period_column))
            return 0

        if args.input:
            with open(args.input, "r", encoding="utf-8") as handle:
                events = json.load(handle)
        elif args.event_time:
            events = [{"sku": args.sku, "event_time": args.event_time, "type": args.type, "period": args.period}]
        else:
            parser.error("解析单条事件时必须提供 --event-time")

        results = []
        unresolved = 0
        for event in events:
            expire, reason = expiry(event.get("event_time"), matching_rule(event, rules))
            if expire is None:
                unresolved += 1
            results.append({
                "sku": event.get("sku"),
                "event_time": event.get("event_time"),
                "type": event.get("type"),
                "expire_time": expire.strftime("%Y-%m-%d %H:%M:%S") if expire else None,
                "resolution": reason,
            })

        payload = {
            "resolved": results,
            "unresolved_count": unresolved,
            "note": "解析不出的条目应标为「未知」单独统计。",
        }
        if args.output:
            with open(args.output, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
            print("已写出 {} 条（其中 {} 条无法解析）-> {}".format(len(results), unresolved, args.output))
        else:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
    except (OSError, ValueError, OverflowError) as exc:
        parser.error(str(exc))

    return 0


if __name__ == "__main__":
    sys.exit(main())
