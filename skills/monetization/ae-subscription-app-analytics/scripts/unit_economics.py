#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compute subscription metrics from the atomic field contract.

Usage:
    python3 unit_economics.py --atoms atoms.json --output ratios.json

The same C7 conventions apply to total revenue and every cumulative window.
With refund_handling=excluded, each window needs its own matching refund
amount. Pass zero only when measured. With refund_handling=negative, revenue
already includes refunds. Unconfirmed C7 inputs leave all net metrics
unknown. Keep the original input amounts for reporting their source basis.

For acquisition metrics, cohort_scope and cost_scope identify the same
verified acquisition cohort, attribution, currency, dates and grouping.
acquisition_basis selects the acquired-user count. That count must equal
cohort_users, which is the denominator for revenue_dN and the daily curve.
See references/subscription_metric_definitions.md for the field contract.
"""

import argparse
import json
import math
import sys


WINDOW_DAYS = (0, 1, 3, 7, 30)
ACQUISITION_COUNT_KEYS = {
    "install": "install_count",
    "activation": "activation_count",
    "paying": "paying_users",
}


def safe_divide(numerator, denominator):
    """Return (value, reason) for ratios with positive denominators."""
    if numerator is None or denominator is None:
        return None, "分子或分母缺失"
    if denominator <= 0:
        return None, "分母为 0 或负数，无法计算"
    return numerator / denominator, None


def normalize_revenue_basis(atoms, notes):
    basis = atoms.get("revenue_basis")
    if basis in ("before_share", "after_share"):
        return basis
    notes["revenue_basis"] = "未确认收入分成口径，净收入指标无法计算。"
    return None


def normalize_refund_handling(atoms, notes):
    handling = atoms.get("refund_handling")
    if handling in ("negative", "excluded"):
        return handling
    notes["refund_handling"] = "未确认退款口径，净收入指标无法计算。"
    return None


def aligned_acquisition_cac(atoms):
    """Verify the shared acquisition scope and return an unrounded CAC."""
    scope = atoms.get("cohort_scope")
    if not isinstance(scope, str) or not scope.strip() or scope != atoms.get("cost_scope"):
        return None, "需要一致的 cohort_scope 和 cost_scope，确认收入与成本的获客范围一致"

    count_key = ACQUISITION_COUNT_KEYS.get(atoms.get("acquisition_basis"))
    cohort_users = atoms.get("cohort_users")
    if not count_key or cohort_users is None or cohort_users <= 0 or atoms.get(count_key) != cohort_users:
        return None, "LTV 人数与所选获客人数须一致且大于 0"

    cost = atoms.get("ad_cost")
    if cost is None or cost < 0:
        return None, "需要同一获客范围内的有效投放成本"
    return cost / cohort_users, None


def resolve_payback(ltv_curve, cac, window_ltvs):
    """Merge matched daily and window observations to find the first recovery day."""
    if cac is None or cac <= 0:
        return None, "需要大于 0 的匹配获客成本"

    points = {}
    for point in ltv_curve:
        day, ltv = point.get("day"), point.get("ltv")
        if ltv is None or type(day) is not int or day < 0:
            continue
        if day in points:
            return None, "LTV 曲线包含重复的 D{} 观测值，需核对后判断回本".format(day)
        points[day] = ltv

    for day, ltv in window_ltvs.items():
        if ltv is None:
            continue
        curve_ltv = points.get(day)
        if curve_ltv is not None and (
                not math.isclose(curve_ltv, ltv, rel_tol=1e-12, abs_tol=1e-12)
                or (curve_ltv >= cac) != (ltv >= cac)):
            return None, "曲线 D{0} LTV 与 D{0} 累计净收入计算结果不一致，需核对后判断回本".format(day)
        points[day] = ltv

    if not points:
        return None, "缺少同口径的 LTV 观测值，无法判断回本"

    complete = True
    for expected_day, (day, ltv) in enumerate(sorted(points.items())):
        complete = complete and day == expected_day
        if ltv >= cac:
            if complete:
                return day, ""
            return day, "粗估上界：已在 D{} 观察到回本。缺少部分观测日，确切首日待确认".format(day)

    if complete:
        return None, "截至 D{} 的逐日净 LTV 均低于 CAC".format(max(points))
    return None, "已观测至 D{}，观测值均低于 CAC。缺失日期的回本情况待确认".format(max(points))


def build_ratios(atoms):
    ratios = {"_formulas": {}, "_notes": {}}
    notes = ratios["_notes"]

    def record(name, numerator, denominator, formula):
        value, reason = safe_divide(numerator, denominator)
        ratios[name] = round(value, 4) if value is not None else None
        if reason and name not in notes:
            notes[name] = reason
        ratios["_formulas"][name] = formula

    basis = normalize_revenue_basis(atoms, notes)
    refund_handling = normalize_refund_handling(atoms, notes)
    share_ratio = atoms.get("share_ratio")
    if basis == "before_share" and (
            type(share_ratio) not in (int, float) or not 0 <= share_ratio <= 1):
        notes["share_ratio"] = "缺少有效的分成比例，净收入指标无法计算。"
    convention_reason = (
        notes.get("revenue_basis") or notes.get("refund_handling") or notes.get("share_ratio")
    )

    def net_amount(amount, refund, metric):
        if convention_reason:
            notes[metric] = convention_reason
            return None
        if amount is None:
            return None
        if refund_handling == "excluded":
            if refund is None or refund < 0:
                notes[metric] = "缺少匹配窗口的有效退款金额，无法计算净收入"
                return None
            amount -= refund
        if basis == "before_share":
            amount *= share_ratio
        return amount

    revenue_total = atoms.get("revenue_total")
    refund_amount = atoms.get("refund_amount")
    paying_users = atoms.get("paying_users")
    active_users = atoms.get("active_users")
    cohort_users = atoms.get("cohort_users")
    ad_cost = atoms.get("ad_cost")
    cancelled = atoms.get("cancelled")

    net_revenue = net_amount(revenue_total, refund_amount, "net_revenue")
    ratios["net_revenue"] = round(net_revenue, 4) if net_revenue is not None else None
    if convention_reason:
        ratios["_revenue_basis_applied"] = convention_reason
    else:
        basis_label = "分成前金额乘以 share_ratio" if basis == "before_share" else "金额已按分成后口径提供"
        refund_label = "扣减匹配窗口的退款" if refund_handling == "excluded" else "收入已含退款"
        ratios["_revenue_basis_applied"] = "{}。{}".format(basis_label, refund_label)

    record("arpu_active", net_revenue, active_users, "净收入 / 活跃用户数")
    record("arpu_cohort", net_revenue, cohort_users, "净收入 / cohort 用户数")
    record("arppu", net_revenue, paying_users, "净收入 / 付费用户数")
    record("pay_rate_active", paying_users, active_users, "付费用户数 / 活跃用户数")

    for acquisition_basis, count_key in ACQUISITION_COUNT_KEYS.items():
        record("cac_by_" + acquisition_basis, ad_cost, atoms.get(count_key), "投放成本 / " + count_key)

    acquisition_cac, alignment_reason = aligned_acquisition_cac(atoms)
    ratios["cac_aligned"] = round(acquisition_cac, 4) if acquisition_cac is not None else None
    ratios["_formulas"]["cac_aligned"] = "同一获客范围的投放成本 / cohort 用户数"
    if alignment_reason:
        notes["cac_aligned"] = alignment_reason

    net_windows = {}
    for day in WINDOW_DAYS:
        suffix = "d{}".format(day)
        ltv_key = "ltv_" + suffix
        roi_key = "roi_" + suffix
        net = net_amount(atoms.get("revenue_" + suffix), atoms.get("refund_" + suffix), ltv_key)
        net_windows[day] = net
        ratios["net_revenue_" + suffix] = round(net, 4) if net is not None else None
        record(ltv_key, net, cohort_users, "D{} 净收入 / cohort 用户数".format(day))
        if alignment_reason or convention_reason:
            notes[roi_key] = alignment_reason or convention_reason
        record(roi_key, net, ad_cost if acquisition_cac is not None else None,
               "同一获客范围的 D{} 净收入 / 投放成本".format(day))

    ratios["roi_d30_by_install"] = ratios["roi_d30"] if atoms.get("acquisition_basis") == "install" else None
    ratios["_formulas"]["roi_d30_by_install"] = "安装用户范围内的 D30 净收入 / 投放成本"
    if ratios["roi_d30_by_install"] is None:
        notes["roi_d30_by_install"] = notes.get("roi_d30", "本次请使用所选获客口径的 roi_d30")

    payback_days = None
    payback_reason = alignment_reason or convention_reason
    if payback_reason is None:
        curve = []
        if atoms.get("revenue_curve") or atoms.get("ltv_curve"):
            if atoms.get("ltv_curve_scope") != atoms.get("cohort_scope"):
                notes["ltv_curve_scope"] = "曲线需要匹配已确认的 cohort_scope"
            elif atoms.get("revenue_curve"):
                for point in atoms["revenue_curve"]:
                    day = point.get("day")
                    net = net_amount(point.get("revenue"), point.get("refund"), "revenue_curve_D{}".format(day))
                    ltv, _ = safe_divide(net, cohort_users)
                    curve.append({"day": day, "ltv": ltv})
            else:
                curve = atoms["ltv_curve"]

        window_ltvs = {day: safe_divide(net, cohort_users)[0] for day, net in net_windows.items()}
        payback_days, payback_reason = resolve_payback(curve, acquisition_cac, window_ltvs)
    ratios["payback_days"] = payback_days
    ratios["_formulas"]["payback_days"] = "同一获客范围内累计净 LTV 首次达到 CAC 的观测日"
    if payback_reason:
        notes["payback_days"] = payback_reason

    if refund_amount is not None and refund_amount < 0:
        refund_amount = None
    gross_revenue = revenue_total if basis is not None and refund_handling is not None else None
    if refund_handling == "negative" and gross_revenue is not None and refund_amount is not None:
        gross_revenue += refund_amount
    record("refund_rate_by_order", atoms.get("refund_orders"), atoms.get("paid_orders"), "退款单数 / 付费单数")
    record("refund_rate_by_amount", refund_amount, gross_revenue, "退款金额 / 扣减退款前的收入")
    record("churn_rate_by_cohort", cancelled, cohort_users, "取消数 / cohort 用户数")
    record("churn_rate_by_active", cancelled, active_users, "取消数 / 活跃用户数")
    return ratios


def report_missing_atoms(atoms):
    """List required fields and explicit nulls from selected inputs."""
    expected = [
        "revenue_basis", "refund_handling", "revenue_total", "refund_amount",
        "paying_users", "active_users", "cohort_users", "cancelled",
        "paid_orders", "refund_orders",
    ]
    if atoms.get("revenue_basis") == "before_share":
        expected.append("share_ratio")
    for day in WINDOW_DAYS:
        expected.append("revenue_d{}".format(day))
        if atoms.get("refund_handling") == "excluded" and atoms.get("revenue_d{}".format(day)) is not None:
            expected.append("refund_d{}".format(day))
    if atoms.get("ad_cost") is not None:
        expected.extend(["cohort_scope", "cost_scope", "acquisition_basis"])
        count_key = ACQUISITION_COUNT_KEYS.get(atoms.get("acquisition_basis"))
        if count_key and count_key not in expected:
            expected.append(count_key)
    if atoms.get("revenue_curve") or atoms.get("ltv_curve"):
        expected.append("ltv_curve_scope")
    return [key for key in expected if atoms.get(key) is None]


def main():
    parser = argparse.ArgumentParser(description="原子字段计算订阅指标")
    parser.add_argument("--atoms", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    with open(args.atoms, "r", encoding="utf-8") as handle:
        atoms = json.load(handle)

    ratios = build_ratios(atoms)
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(ratios, handle, ensure_ascii=False, indent=2)

    metrics = [value for key, value in ratios.items() if not key.startswith("_")]
    null_count = sum(value is None for value in metrics)
    print("已计算 {} 个指标，{} 个为 null。结果写入 {}".format(len(metrics), null_count, args.output))
    print("计算口径为 {}".format(ratios["_revenue_basis_applied"]))

    missing = report_missing_atoms(atoms)
    if missing:
        print("输入里没有这些原子字段或其值为 null：{}".format(", ".join(missing)), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
