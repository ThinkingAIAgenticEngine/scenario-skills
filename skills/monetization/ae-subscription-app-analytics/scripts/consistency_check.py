#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check subscription counts for one population under its confirmed conventions.

Usage:
    python3 consistency_check.py --metrics metrics.json --conventions conventions.json \
        --output consistency_check.json

The metrics file supplies total and active_users (legacy active also works).
It can supply optional counts such as intermediate and cancelled. Conventions
may declare metric_keys to map logical names to queried keys and identities
containing name, left, and right (a list of count names). Pass the
baseline's confirmed scope identifier as --scope-id to bind a passing
result to the scope, counts, and check policy used in the report.

Exit codes: 0 when all applicable checks pass, 1 when a check fails,
2 when an input file or its top-level structure is invalid.
"""

import argparse
import json
import math
import sys

BOUND_RULES = (
    (("active",), "有效订阅不应超过订阅总数"),
    (("cancelled",), "取消数不应超过订阅总数"),
    (("intermediate",), "中间态数不应超过订阅总数"),
)


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError("{} 必须包含 JSON 对象".format(path))
    return value


def finite_number(value):
    return type(value) is int or type(value) is float and math.isfinite(value)


def check_non_negative(metrics):
    """Check numeric count atoms, including counts without a boundary relation."""
    return [
        {
            "metric": key,
            "value": value if finite_number(value) else None,
            "reason": "计数必须是有限非负数",
        }
        for key, value in sorted(metrics.items())
        if type(value) in (int, float, bool) and (not finite_number(value) or value < 0)
    ]


def invalid_counts(metrics, keys):
    return [key for key in keys if not finite_number(metrics.get(key))]


def check_identities(metrics, identities, key_map):
    """A declared identity is applicable and requires every operand."""
    results = []
    for identity in identities:
        if not isinstance(identity, dict):
            results.append({"status": "fail", "reason": "恒等式声明必须是对象"})
            continue

        name = identity.get("name", "未命名恒等式")
        left = identity.get("left")
        right = identity.get("right")
        if not isinstance(left, str) or not left or not isinstance(right, list) or not right or any(
            not isinstance(key, str) or not key for key in right
        ):
            results.append({"name": name, "status": "fail",
                            "reason": "恒等式必须声明左侧指标与非空右侧指标列表"})
            continue

        left_key = key_map.get(left, left)
        right_keys = [key_map.get(key, key) for key in right]
        invalid = invalid_counts(metrics, [left_key, *right_keys])
        if invalid:
            results.append({
                "name": name,
                "status": "fail",
                "reason": "恒等式所需指标缺失或无效：{}".format(", ".join(invalid)),
            })
            continue

        left_value = metrics[left_key]
        right_value = sum(metrics[key] for key in right_keys)
        diff = left_value - right_value
        passed = abs(diff) < 1e-9
        results.append({
            "name": name,
            "status": "pass" if passed else "fail",
            "left": {"key": left_key, "value": left_value},
            "right": {"keys": right_keys, "value": right_value},
            "diff": diff,
            "reason": "" if passed else "恒等式不成立，差异 {}。请检查状态映射与口径定义。".format(diff),
        })
    return results


def check_upper_bounds(metrics, key_map, declared_keys):
    """Check the required active count and any supplied or declared optional counts."""
    results = []
    total_key = key_map.get("total", "total")
    rules = BOUND_RULES
    if "active_unknown" in declared_keys or "active_unknown" in metrics:
        rules += ((("active", "active_unknown"), "有效订阅数与有效性未知数之和不应超过订阅总数"),)

    for logical_keys, message in rules:
        keys = [key_map.get(key, key) for key in logical_keys]
        left = " + ".join(keys)
        operands = [*keys, total_key]
        result = {"rule": "边界关系", "pair": "{} vs {}".format(left, total_key), "checked": False}
        missing = invalid_counts(metrics, operands)
        optional_key = logical_keys[-1]
        if optional_key != "active" and optional_key not in declared_keys and keys[-1] not in metrics:
            result.update(status="skipped", reason="可选指标未提供")
        elif missing:
            result.update(
                status="fail",
                reason="边界检查所需指标缺失或无效：{}。请检查原子字段名称或 metric_keys 绑定。".format(", ".join(missing)),
            )
        elif len(set(operands)) != len(operands):
            result.update(status="fail", reason="边界检查的各项指标必须绑定到不同字段")
        else:
            observed = sum(metrics[key] for key in keys)
            passed = observed <= metrics[total_key]
            result.update(
                status="pass" if passed else "fail",
                checked=True,
                reason="" if passed else "{}（{} = {} > {} = {}）".format(
                    message, left, observed, total_key, metrics[total_key]
                ),
            )
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description="订阅口径自洽性校验")
    parser.add_argument("--metrics", required=True, help="计数指标 JSON 文件")
    parser.add_argument("--conventions", help="口径文件（含可选 identities / metric_keys 声明）")
    parser.add_argument("--scope-id", help="当前运行中已确认的人群及分组范围标识")
    parser.add_argument("--output", required=True, help="校验结果输出路径")
    args = parser.parse_args()

    try:
        metrics = load_json(args.metrics)
        conventions = load_json(args.conventions) if args.conventions else {}
        identities = conventions.get("identities")
        declared_keys = conventions.get("metric_keys")
        identities = [] if identities is None else identities
        declared_keys = {} if declared_keys is None else declared_keys
        if not isinstance(identities, list):
            raise ValueError("identities 必须是数组")
        if not isinstance(declared_keys, dict) or any(
            not isinstance(key, str) or not key for key in declared_keys.values()
        ):
            raise ValueError("metric_keys 必须将指标名映射到非空字段名")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    key_map = {"active": "active_users" if "active_users" in metrics else "active", **declared_keys}
    violations = check_non_negative(metrics)
    identity_results = check_identities(metrics, identities, key_map)
    bound_results = check_upper_bounds(metrics, key_map, declared_keys)
    identity_failed = any(item["status"] == "fail" for item in identity_results)
    bound_failed = any(item["status"] == "fail" for item in bound_results)
    failed = bool(violations) or identity_failed or bound_failed

    report = {
        "passed": not failed,
        "checks": {
            "non_negative": {
                "status": "fail" if violations else "pass",
                "violations": violations,
            },
            "identities": {
                "status": "fail" if identity_failed else "pass" if identities else "skipped",
                "declared_count": len(identities),
                "results": identity_results,
            },
            "upper_bounds": {
                "status": "fail" if bound_failed else "pass",
                "checked_count": sum(item["checked"] for item in bound_results),
                "skipped_count": sum(item["status"] == "skipped" for item in bound_results),
                "results": bound_results,
            },
        },
    }
    if not failed:
        report["checked_input"] = {
            "scope_id": args.scope_id,
            "counts": metrics,
            "metric_keys": declared_keys,
            "identities": identities,
        }

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)

    if failed:
        print("FAIL: 自洽性校验未通过，详见 {}".format(args.output))
        print("请转 Step 08 诊断分支。")
        return 1
    print("PASS: 自洽性校验通过 -> {}".format(args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
