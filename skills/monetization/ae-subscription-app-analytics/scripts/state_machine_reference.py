#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Evaluate normalized subscription evidence for a bounded reference comparison.

Input is a JSON object of subscription histories grouped by the confirmed
analysis identity. Each history must describe the same subscription chain
and come from the same scope and observation point as the comparison query.
For equal timestamps, keep the source's confirmed event order.

Events have time and type. A canonical subscribe, renew, or trial marks a
billing/lifecycle start. A snapshot can supply state, entitlement_end,
grace_end, entitlement_active, cancelled, paid, and refunded as confirmed
evidence about the current subscription. Verified payment and refund events
provide billing evidence for that cycle. See Step 02 for the evidence contract.

Result fields active and cancelled are independent, with null for unresolved
membership. state describes the result, and tracked_state preserves the C3
category. Use comparable aggregate SQL for report numbers.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

# The Skill package is read-only at runtime.
sys.dont_write_bytecode = True
from period_resolver import add_period, build_period_rules, expiry, matching_rule, normalized, parse_time

SUBSCRIBE_TYPES = {"subscribe", "new", "start"}
RENEW_TYPES = {"renew", "renewal", "resubscribe", "extend"}
TRIAL_TYPES = {"try", "trial", "free_trial"}
PAYMENT_TYPES = {"paid", "payment"}
CANCEL_TYPES = {"cancel", "cancle", "cancelled", "canceled", "unsubscribe", "terminate"}
REFUND_TYPES = {"refund", "refunded", "chargeback", "revoke"}
GRACE_TYPES = {"grace", "grace_period", "billing_retry"}
INTERMEDIATE_TYPES = GRACE_TYPES | {"pending", "retry", "on_hold", "paused", "expired"}

REQUIRED_CONVENTIONS = (
    "C1_cancel_semantics",
    "C2_active_definition",
    "C2_as_of_basis",
    "C9_period_source",
)

VALID = {
    "C1_cancel_semantics": {"immediate", "until_period_end", "grace_period"},
    "C2_active_definition": {"not_cancelled", "not_expired", "paid_not_refunded"},
    "C2_as_of_basis": {"today", "observation_point"},
    "C9_period_source": {"sku_keyword", "explicit_field", "user_specified", "fixed_days"},
}


@dataclass
class SubscriptionEvidence:
    cycle: Optional[dict] = None
    cycle_is_trial: bool = False
    tracked_state: Optional[str] = None
    cancelled: Optional[bool] = None
    trial: bool = False
    paid: Optional[bool] = None
    refunded: Optional[bool] = None
    entitlement_end: Optional[datetime] = None
    entitlement_active: Optional[bool] = None
    grace_end: Optional[datetime] = None
    grace_seen: bool = False


def classify_by_mapping(value, conventions):
    """Resolve a confirmed C3 category without assigning a lifecycle role."""
    mapping = conventions.get("C3_state_mapping") or {}
    if value is None:
        return None
    return mapping.get(str(value)) or mapping.get(normalized(value))


def raw_state_value(event):
    state = event.get("state")
    return event.get("sub_state") if state is None else state


def collect_evidence(events, conventions, period_rules):
    evidence = SubscriptionEvidence()
    trial_values = {rule.value for rule in period_rules if rule.is_trial and rule.field == "type"}
    for event in sorted(events, key=lambda row: parse_time(row["time"])):
        role = normalized(event.get("type"))
        raw_state = raw_state_value(event)
        tracked_state = classify_by_mapping(raw_state, conventions)
        trial_start = role != "snapshot" and (role in TRIAL_TYPES or role in trial_values)
        candidate = {**event, "type": raw_state if raw_state is not None else role}
        rule = matching_rule(candidate, period_rules)
        trial_observed = rule is not None and rule.is_trial

        if trial_start or role in SUBSCRIBE_TYPES or role in RENEW_TYPES:
            evidence = SubscriptionEvidence(
                cycle=event,
                cycle_is_trial=trial_start or trial_observed,
                cancelled=False,
                trial=trial_start or trial_observed,
            )

        if tracked_state is None and role in INTERMEDIATE_TYPES:
            tracked_state = "intermediate"
        if tracked_state == "intermediate" and evidence.tracked_state != "intermediate":
            # Access before this state change does not establish access during it.
            evidence.entitlement_end = None
            evidence.entitlement_active = None
        if tracked_state:
            evidence.tracked_state = tracked_state
        if trial_observed and not evidence.trial:
            # A trial snapshot cannot borrow the previous paid cycle's evidence.
            evidence.trial = True
            evidence.entitlement_end = None
            evidence.entitlement_active = None
            evidence.paid = None
            evidence.refunded = None

        if role in CANCEL_TYPES or tracked_state == "cancelled" or event.get("cancelled") is True:
            if evidence.cancelled is not True:
                # The prior access flag describes the state before cancellation.
                evidence.entitlement_active = None
            evidence.cancelled = True
        if event.get("cancelled") is False:
            evidence.cancelled = False
            evidence.grace_seen = False
            evidence.grace_end = None

        if role in GRACE_TYPES or normalized(raw_state) in GRACE_TYPES:
            if not evidence.grace_seen:
                evidence.entitlement_active = None
            evidence.grace_seen = True
        if role in PAYMENT_TYPES:
            evidence.paid = True
        if role in REFUND_TYPES:
            evidence.refunded = True

        # Normalized flags apply to the same current subscription and cycle.
        for flag in ("paid", "refunded"):
            value = event.get(flag)
            if type(value) is bool:
                setattr(evidence, flag, value)

        # Access flags and bounds from the latest observation belong together.
        access = event.get("entitlement_active")
        entitlement_end = event.get("entitlement_end")
        grace_end = event.get("grace_end")
        has_access_flag = type(access) is bool
        if has_access_flag or entitlement_end is not None or grace_end is not None:
            evidence.entitlement_active = access if has_access_flag else None
            evidence.entitlement_end = parse_time(entitlement_end) if entitlement_end is not None else None
            evidence.grace_end = parse_time(grace_end) if grace_end is not None else None
            evidence.grace_seen = evidence.grace_seen or grace_end is not None

    return evidence


def current_service(evidence, conventions, as_of_moment, period_rules, grace):
    """Determine access using verified service evidence or an actual billing anchor."""
    if evidence.entitlement_active is False:
        return False, "已确认当前服务失效"

    if grace:
        if evidence.grace_end is not None:
            return evidence.grace_end > as_of_moment, "按已确认宽限服务到期时间判断"
        return evidence.entitlement_active, "宽限期服务状态需要已确认的到期时间或访问标记"

    if evidence.entitlement_end is not None:
        return evidence.entitlement_end > as_of_moment, "按已确认服务到期时间判断"
    if evidence.entitlement_active is True:
        return True, "已确认当前服务有效"
    if evidence.tracked_state == "intermediate":
        return None, "当前中间态缺少已确认的服务证据"
    if evidence.cycle is None:
        return None, "缺少已确认的服务证据或实际计费起点"
    if evidence.trial and not evidence.cycle_is_trial:
        return None, "当前试用缺少已确认的实际试用起点"

    cycle = evidence.cycle
    state = raw_state_value(cycle)
    rule = matching_rule({**cycle, "type": state if state is not None else cycle.get("type")}, period_rules)
    if evidence.trial and (rule is None or not rule.is_trial):
        days = conventions.get("C9_trial_days")
        if days is None:
            return None, "缺少已确认的试用时长"
        end = add_period(parse_time(cycle["time"]), "day", days)
        return end > as_of_moment, "按实际试用起点及已确认时长判断"

    end, reason = expiry(cycle["time"], rule)
    if end is None:
        return None, reason
    return end > as_of_moment, reason


def active_membership(evidence, conventions, as_of_moment, period_rules):
    definition = conventions["C2_active_definition"]
    cancellation = conventions["C1_cancel_semantics"]
    trial_counts = conventions.get("C4_trial_counts_as_active")

    if evidence.cancelled is True and cancellation == "immediate":
        return False, "取消后立即失效"
    if evidence.trial and trial_counts is False:
        return False, "试用期不计入有效订阅"

    # Evaluate the selected C2 condition separately from the service boundary.
    if definition == "not_cancelled":
        active = None if evidence.cancelled is None else not evidence.cancelled
        reason = "按已确认的取消状态判断"
    elif definition == "paid_not_refunded":
        if evidence.refunded is True or evidence.paid is False:
            return False, "已退款或已确认未支付"
        refund_known = evidence.refunded is False or conventions.get("C2_refund_history_complete") is True
        active = True if evidence.paid is True and refund_known else None
        reason = "需要当前计费周期的已支付且未退款证据"
    else:
        active = True
        reason = "按服务期判断"

    if active is False:
        return active, reason

    grace = cancellation == "grace_period" and (evidence.cancelled is True or evidence.grace_seen)
    if definition == "not_expired" or evidence.cancelled is True or grace:
        in_service, service_reason = current_service(evidence, conventions, as_of_moment, period_rules, grace)
        if in_service is False:
            return False, service_reason
        if active is True:
            active, reason = in_service, service_reason

    if evidence.trial and trial_counts is None:
        return None, "当前为试用，但缺少 C4_trial_counts_as_active 口径"
    return active, reason


def evaluate_user(events, conventions, as_of_moment, period_rules):
    evidence = collect_evidence(events, conventions, period_rules)
    has_subscription = (
        evidence.cycle is not None
        or evidence.tracked_state in {"active", "cancelled", "intermediate"}
        or evidence.entitlement_end is not None
        or evidence.entitlement_active is not None
        or evidence.grace_end is not None
        or evidence.paid is True
    )
    if not has_subscription:
        state = "orphan_cancel" if evidence.cancelled is True else "unknown"
        return {"state": state, "tracked_state": evidence.tracked_state,
                "active": None, "cancelled": None, "reason": "缺少订阅归属证据"}

    active, reason = active_membership(evidence, conventions, as_of_moment, period_rules)
    if evidence.tracked_state == "intermediate":
        state = "intermediate"
    elif active is None:
        state = "unknown"
    elif evidence.cancelled is True:
        state = "cancelled_in_service" if active else "cancelled"
    elif active:
        state = "active"
    elif evidence.refunded is True and conventions["C2_active_definition"] == "paid_not_refunded":
        state = "refunded"
    elif evidence.trial and conventions.get("C4_trial_counts_as_active") is False:
        state = "trial_excluded"
    elif conventions["C2_active_definition"] == "not_expired":
        state = "expired_pending"
    else:
        state = "inactive"

    return {"state": state, "tracked_state": evidence.tracked_state,
            "active": active, "cancelled": evidence.cancelled, "reason": reason}


def validate_conventions(conventions):
    """Validate the conventions needed by the reference calculation."""
    problems = []
    for key in REQUIRED_CONVENTIONS:
        value = conventions.get(key)
        if value in (None, ""):
            problems.append("缺少必需口径：{}".format(key))
        elif not isinstance(value, str) or value not in VALID[key]:
            problems.append("{} = {!r}，应为 {}".format(key, value, " | ".join(sorted(VALID[key]))))
    for key in ("C4_trial_counts_as_active", "C2_refund_history_complete"):
        value = conventions.get(key)
        if value is not None and type(value) is not bool:
            problems.append("{} 必须是布尔值".format(key))
    return problems


def main():
    parser = argparse.ArgumentParser(description="订阅状态机参考实现（对照用）")
    parser.add_argument("--events", required=True)
    parser.add_argument("--conventions", required=True)
    parser.add_argument("--as-of", dest="as_of", required=True)
    parser.add_argument("--output")
    args = parser.parse_args()

    with open(args.events, "r", encoding="utf-8") as handle:
        users = json.load(handle)
    with open(args.conventions, "r", encoding="utf-8") as handle:
        conventions = json.load(handle)

    problems = validate_conventions(conventions)
    if not problems:
        try:
            period_rules = build_period_rules(conventions)
        except ValueError as error:
            problems.append(str(error))
    if problems:
        print("口径不完整，拒绝运行对照实验：", file=sys.stderr)
        for item in problems:
            print("  - {}".format(item), file=sys.stderr)
        print(
            "\n对照实验的前提是两边用同一套口径。缺口径时继续跑会算出与查询层不同的口径，"
            "报出假的「不一致」。请先在 conventions.json 补齐（见 subscription_conventions.md）。",
            file=sys.stderr,
        )
        return 2

    as_of_moment = parse_time(args.as_of)
    basis = conventions.get("C2_as_of_basis")

    # Historical snapshots use only events available at the observation time.
    notes = []
    truncated_users = 0
    prepared = {}
    for user_id, events in users.items():
        if basis == "observation_point":
            kept = [e for e in events if parse_time(e["time"]) <= as_of_moment]
            if len(kept) != len(events):
                truncated_users += 1
            prepared[user_id] = kept
        else:
            prepared[user_id] = events
            future = [e for e in events if parse_time(e["time"]) > as_of_moment]
            if future:
                truncated_users += 1

    if basis == "observation_point":
        notes.append(
            "已按 C2_as_of_basis=observation_point 截断：只使用 as_of（{}）之前的事件；"
            "{} 个用户有被截断的事件。使用后续事件可能改变该时点的取消、服务或计费状态。".format(
                args.as_of, truncated_users
            )
        )
    elif truncated_users:
        notes.append(
            "⚠️ C2_as_of_basis=today，但有 {} 个用户在 as_of（{}）之后仍有事件。"
            "后续事件可能改变历史状态。请使用实际的当期时点，或用 observation_point 计算历史快照。".format(
                truncated_users, args.as_of
            )
        )

    states = {}
    distribution = {}
    for user_id, events in prepared.items():
        outcome = evaluate_user(events, conventions, as_of_moment, period_rules)
        states[user_id] = outcome
        state = outcome["state"]
        distribution[state] = distribution.get(state, 0) + 1

    payload = {
        "as_of": args.as_of,
        "applied_conventions": {
            key: conventions.get(key) for key in (*REQUIRED_CONVENTIONS, "C4_trial_counts_as_active", "C2_refund_history_complete")
        },
        "notes": notes,
        "state_distribution": distribution,
        "user_states": states,
        "usage": "本输出用于参考对照。请先核对两侧使用相同的订阅身份、事件范围、证据和统计口径。",
    }

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        print("已评估 {} 个用户 -> {}".format(len(states), args.output))
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))

    for note in notes:
        print("ℹ️ {}".format(note), file=sys.stdout if args.output else sys.stderr)

    unknown_count = distribution.get("unknown", 0)
    if unknown_count:
        print("⚠️ 有 {} 个用户状态为 unknown —— 需检查周期解析或事件映射。".format(
            unknown_count
        ), file=sys.stdout if args.output else sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
