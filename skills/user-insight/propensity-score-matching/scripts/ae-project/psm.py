#!/usr/bin/env python3
"""Internal propensity score matching engine for verified AE user-level rows."""

import csv
import json
import math
import statistics
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from operator import mul
from pathlib import Path


EPS = 1e-9


class NoMatches(ValueError):
    """The caliper left no complete matched sets."""


def sigmoid(value):
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


def logit(value):
    value = min(max(value, 1e-6), 1.0 - 1e-6)
    return math.log(value / (1.0 - value))


def weighted_mean(values, weights):
    total = sum(weights)
    return sum(v * w for v, w in zip(values, weights)) / total


def weighted_var(values, weights):
    mean = weighted_mean(values, weights)
    total = sum(weights)
    return sum(w * (v - mean) ** 2 for v, w in zip(values, weights)) / total


def smd(t_values, c_values, scale, t_weights=None, c_weights=None):
    t_weights = t_weights or [1.0] * len(t_values)
    c_weights = c_weights or [1.0] * len(c_values)
    mt = weighted_mean(t_values, t_weights)
    mc = weighted_mean(c_values, c_weights)
    if scale == 0:
        return 0.0 if mt == mc else math.copysign(float("inf"), mt - mc)
    return (mt - mc) / scale


def load_rows(records, args, covariates):
    required = [args.id_col, args.treatment_col] + covariates
    if args.outcome_col:
        required.append(args.outcome_col)
    kept = []
    missing_covariates = {str(group): Counter() for group in (0, 1)}
    input_counts, exclusions, missing_outcomes = Counter(), Counter(), Counter()
    seen_ids = set()
    for line_no, raw in enumerate(records, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Expected an AE row object at record {line_no}")
        missing = [name for name in required if name not in raw]
        if missing:
            raise ValueError(f"Missing AE columns at record {line_no}: " + ", ".join(missing))
        identity = raw[args.id_col]
        if type(identity) not in (str, int) or not str(identity).strip():
            raise ValueError(f"Invalid user ID at record {line_no}")
        user_id = str(identity).strip()
        if user_id in seen_ids:
            raise ValueError(f"Duplicate user ID at record {line_no}")
        seen_ids.add(user_id)
        treatment_value = str(raw[args.treatment_col]).strip()
        if treatment_value not in ("0", "1"):
            raise ValueError(f"Treatment must be 0 or 1 at record {line_no}")
        treatment = int(treatment_value)
        group = str(treatment)
        input_counts[group] += 1
        xs = []
        missing_names = []
        for name in covariates:
            value = raw[name]
            if value is None or (isinstance(value, str) and not value.strip()):
                missing_names.append(name)
                continue
            try:
                numeric_value = float(value)
                if isinstance(value, bool) or not math.isfinite(numeric_value):
                    raise ValueError
            except (TypeError, ValueError):
                raise ValueError(f"Non-finite or invalid covariate {name} at record {line_no}") from None
            xs.append(numeric_value)
        outcome = None
        if args.outcome_col:
            try:
                value = raw[args.outcome_col]
                parsed = float(value)
                if not isinstance(value, bool) and math.isfinite(parsed):
                    outcome = parsed
            except (TypeError, ValueError):
                pass
            if outcome is None:
                missing_outcomes[group] += 1
        if missing_names:
            missing_covariates[group].update(missing_names)
            exclusions[group] += 1
            continue
        kept.append({"id": user_id, "t": treatment, "x": xs, "outcome": outcome})
    if len(kept) < 4:
        raise ValueError("Fewer than four complete rows remain")
    if sum(row["t"] for row in kept) < 2 or sum(1 - row["t"] for row in kept) < 2:
        raise ValueError("Treatment and control groups must each contain at least two users")
    kept.sort(key=lambda row: row["id"])
    groups = ("0", "1")
    return kept, {
        "rows_received": sum(input_counts.values()),
        "rows_dropped_missing_or_invalid": sum(exclusions.values()),
        "eligible_by_treatment": {group: input_counts[group] for group in groups},
        "excluded_missing_baseline_by_treatment": {group: exclusions[group] for group in groups},
        "missing_baseline_by_treatment": {group: dict(missing_covariates[group]) for group in groups},
        "missing_or_invalid_outcome_by_treatment": (
            {group: missing_outcomes[group] for group in groups} if args.outcome_col else None
        ),
    }


def standardize(rows):
    width = len(rows[0]["x"])
    means = [statistics.fmean(row["x"][j] for row in rows) for j in range(width)]
    scales = []
    for j in range(width):
        values = [row["x"][j] for row in rows]
        scale = statistics.pstdev(values)
        scales.append(scale if scale > EPS else 1.0)
    matrix = [[1.0] + [(row["x"][j] - means[j]) / scales[j] for j in range(width)] for row in rows]
    return matrix


def dot(left, right):
    return sum(map(mul, left, right))


def fit_logistic(matrix, labels, max_iterations, l2):
    """Fit the same L2 objective with limited-memory BFGS and loss backtracking."""
    width = len(matrix[0])
    beta = [0.0] * width
    sample_count = len(labels)

    def objective(weights):
        gradient = [0.0] * width
        loss = 0.0
        for row, label in zip(matrix, labels):
            linear = dot(weights, row)
            signed = -linear if label else linear
            loss += max(signed, 0.0) + math.log1p(math.exp(-abs(signed)))
            residual = sigmoid(linear) - label
            for j, value in enumerate(row):
                gradient[j] += residual * value
        loss = loss / sample_count + 0.5 * l2 * dot(weights[1:], weights[1:])
        gradient = [value / sample_count for value in gradient]
        for j in range(1, width):
            gradient[j] += l2 * weights[j]
        return loss, gradient

    loss, gradient = objective(beta)
    history = []
    for iteration in range(max_iterations + 1):
        if max(map(abs, gradient)) <= 1e-7:
            return beta, iteration, loss, True
        if iteration == max_iterations:
            return beta, iteration, loss, False
        direction = gradient[:]
        alphas = []
        for offset, delta, inverse in reversed(history):
            alpha = inverse * dot(offset, direction)
            alphas.append(alpha)
            direction = [value - alpha * change for value, change in zip(direction, delta)]
        if history:
            offset, delta, _ = history[-1]
            scale = dot(offset, delta) / dot(delta, delta)
            direction = [value * scale for value in direction]
        for (offset, delta, inverse), alpha in zip(history, reversed(alphas)):
            adjustment = alpha - inverse * dot(delta, direction)
            direction = [value + adjustment * change for value, change in zip(direction, offset)]
        slope = -dot(gradient, direction)
        if slope >= 0:
            history.clear()
            direction = gradient
            slope = -dot(gradient, gradient)

        step = 1.0
        for _ in range(25):
            candidate = [weight - step * value for weight, value in zip(beta, direction)]
            next_loss, next_gradient = objective(candidate)
            if math.isfinite(next_loss) and next_loss <= loss + 1e-4 * step * slope:
                break
            step *= 0.5
        else:
            return beta, iteration, loss, False
        offset = [new - old for new, old in zip(candidate, beta)]
        delta = [new - old for new, old in zip(next_gradient, gradient)]
        curvature = dot(offset, delta)
        if curvature > 1e-14:
            history.append((offset, delta, 1.0 / curvature))
            history = history[-8:]
        beta, loss, gradient = candidate, next_loss, next_gradient


def match_rows(rows, ratio, caliper_multiplier, with_replacement):
    treated = [i for i, row in enumerate(rows) if row["t"] == 1 and row["in_support"]]
    controls = [i for i, row in enumerate(rows) if row["t"] == 0 and row["in_support"]]
    pooled_logits = [rows[i]["logit"] for i in treated + controls]
    caliper = caliper_multiplier * statistics.pstdev(pooled_logits)
    controls.sort(key=lambda i: (rows[i]["logit"], i))
    control_logits = [rows[i]["logit"] for i in controls]

    def nearest_distance(i):
        score = rows[i]["logit"]
        split = bisect_left(control_logits, score)
        return min(abs(logit_value - score) for logit_value in control_logits[max(0, split - 1):split + 1])

    treated.sort(key=nearest_distance, reverse=True)
    used, pairs = set(), []
    for ti in treated:
        selected = []
        score = rows[ti]["logit"]
        low = bisect_left(control_logits, math.nextafter(score - caliper, -math.inf))
        high = bisect_right(control_logits, math.nextafter(score + caliper, math.inf))
        candidates = sorted((abs(rows[ci]["logit"] - score), ci) for ci in controls[low:high])
        for distance, ci in candidates:
            if distance > caliper:
                break
            if not with_replacement and ci in used:
                continue
            selected.append((distance, ci))
            if len(selected) == ratio:
                break
        if len(selected) != ratio:
            continue
        for distance, ci in selected:
            pairs.append((ti, ci, distance, 1.0 / ratio))
            if not with_replacement:
                used.add(ci)
    return pairs, caliper, len(treated), len(controls)


def balance(rows, covariates, pairs):
    before_t = [row for row in rows if row["t"] == 1]
    before_c = [row for row in rows if row["t"] == 0]
    treated_ids = sorted(set(ti for ti, _, _, _ in pairs))
    after_t = [rows[i] for i in treated_ids]
    after_c = [rows[ci] for _, ci, _, _ in pairs]
    control_weights = [weight for _, _, _, weight in pairs]
    def compare(get_value):
        initial_t = [get_value(row) for row in before_t]
        initial_c = [get_value(row) for row in before_c]
        scale = math.hypot(statistics.pstdev(initial_t), statistics.pstdev(initial_c)) / math.sqrt(2.0)
        return {
            "smd_before": smd(initial_t, initial_c, scale),
            "smd_after": smd(
                [get_value(row) for row in after_t],
                [get_value(row) for row in after_c],
                scale,
                [1.0] * len(after_t),
                control_weights,
            ),
        }
    result = {name: compare(lambda row: row["x"][j]) for j, name in enumerate(covariates)}
    result["propensity_score"] = compare(lambda row: row["score"])
    return result


def estimate_att(rows, pairs):
    grouped = {}
    for ti, ci, _, _ in pairs:
        grouped.setdefault(ti, []).append(ci)
    effects = []
    for ti, controls in grouped.items():
        control_mean = statistics.fmean(rows[ci]["outcome"] for ci in controls)
        effects.append(rows[ti]["outcome"] - control_mean)
    att = statistics.fmean(effects)
    reused = len({ci for _, ci, _, _ in pairs}) < len(pairs)
    se = None if reused or len(effects) < 2 else statistics.stdev(effects) / math.sqrt(len(effects))
    treated_mean = statistics.fmean(rows[ti]["outcome"] for ti in grouped)
    control_mean = statistics.fmean(
        statistics.fmean(rows[ci]["outcome"] for ci in controls)
        for controls in grouped.values()
    )
    return {
        "att": att,
        "treated_mean": treated_mean,
        "matched_control_mean": control_mean,
        "relative_lift": att / control_mean if control_mean > EPS else None,
        "standard_error_approx": se,
        "ci95_approx": [att - 1.96 * se, att + 1.96 * se] if se is not None else None,
        "uncertainty_method": (
            "unavailable_reused_controls" if reused else
            "matched_set_differences_normal_approximation" if se is not None else
            "unavailable_single_matched_set"
        ),
    }


def finite_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: finite_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [finite_json(v) for v in value]
    return value


@dataclass
class PreparedMatch:
    rows: list
    input_audit: dict
    covariates: list
    model: dict
    support: list


def validate_settings(args):
    if args.ratio < 1:
        raise ValueError("--ratio must be at least 1")
    if not math.isfinite(args.caliper) or args.caliper <= 0:
        raise ValueError("--caliper must be finite and positive")
    if args.max_iterations < 1 or not math.isfinite(args.l2) or args.l2 <= 0:
        raise ValueError("Use positive iterations and a finite positive L2 penalty")
    covariates = [name.strip() for name in args.covariates.split(",") if name.strip()]
    if not covariates:
        raise ValueError("At least one covariate is required")
    input_roles = [args.id_col, args.treatment_col] + covariates
    if args.outcome_col:
        input_roles.append(args.outcome_col)
    if len(set(input_roles)) != len(input_roles):
        raise ValueError("ID, treatment, outcome and covariates must use distinct columns")
    if "propensity_score" in covariates:
        raise ValueError("propensity_score is reserved for model diagnostics")
    return covariates


def prepare(records, args, covariates):
    rows, input_audit = load_rows(records, args, covariates)
    matrix = standardize(rows)
    labels = [row["t"] for row in rows]
    beta, iterations, loss, converged = fit_logistic(
        matrix, labels, args.max_iterations, args.l2
    )
    for row, vector in zip(rows, matrix):
        row["score"] = sigmoid(dot(beta, vector))
        row["logit"] = logit(row["score"])
    t_scores = [row["score"] for row in rows if row["t"] == 1]
    c_scores = [row["score"] for row in rows if row["t"] == 0]
    support_low = max(min(t_scores), min(c_scores))
    support_high = min(max(t_scores), max(c_scores))
    if support_low > support_high:
        raise ValueError("No common propensity-score support between groups")
    for row in rows:
        row["in_support"] = support_low <= row["score"] <= support_high
    model = {
        "type": "logistic_regression_l2",
        "optimizer": "lbfgs",
        "iterations": iterations,
        "loss": loss,
        "converged": converged,
        "coefficients": {"intercept": beta[0], **dict(zip(covariates, beta[1:]))},
    }
    return PreparedMatch(rows, input_audit, covariates, model, [support_low, support_high])


def evaluate(prepared, args, caliper_multiplier):
    rows = prepared.rows
    input_audit = prepared.input_audit
    pairs, caliper, eligible_t, eligible_c = match_rows(
        rows, args.ratio, caliper_multiplier, args.with_replacement
    )
    matched_t = len(set(ti for ti, _, _, _ in pairs))
    if not pairs:
        raise NoMatches("No matches found within the caliper")
    diagnostics = balance(rows, prepared.covariates, pairs)
    max_after = max(abs(item["smd_after"]) for item in diagnostics.values())
    control_usage = Counter(ci for _, ci, _, _ in pairs)
    control_ess = len(pairs) ** 2 / sum(count ** 2 for count in control_usage.values())
    eligible_by_group = input_audit["eligible_by_treatment"]
    baseline_loss_rates = {
        group: input_audit["excluded_missing_baseline_by_treatment"][group] / eligible_by_group[group]
        for group in ("0", "1")
    }
    match_rate = matched_t / eligible_by_group["1"]
    blocked = []
    warnings = []
    if not prepared.model["converged"]:
        blocked.append("model_did_not_converge")
    if match_rate < 0.70:
        blocked.append("treated_match_rate_below_0_70")
    if max_after >= 0.20 or not math.isfinite(max_after):
        blocked.append("post_match_smd_at_least_0_20_or_undefined")
    elif max_after >= 0.10:
        warnings.append("post_match_smd_at_least_0_10")
    if max(baseline_loss_rates.values()) > 0.10:
        blocked.append("baseline_exclusions_above_10_percent_in_arm")
    elif max(baseline_loss_rates.values()) > 0.05:
        warnings.append("baseline_exclusions_above_5_percent_in_arm")
    match_quality = "FAIL" if blocked else "WARN" if warnings else "PASS"
    report = {
        "input": {
            **input_audit,
            "rows_complete": len(rows),
            "treated": sum(row["t"] for row in rows),
            "control": sum(1 - row["t"] for row in rows),
            "covariates": prepared.covariates,
        },
        "model": prepared.model,
        "matching": {
            "estimand": "ATT",
            "effect_population": "matched_treated_users",
            "ratio": args.ratio,
            "with_replacement": args.with_replacement,
            "caliper_multiplier": caliper_multiplier,
            "caliper_logit": caliper,
            "common_support": prepared.support,
            "eligible_treated": eligible_t,
            "eligible_control": eligible_c,
            "matched_treated": matched_t,
            "matched_pairs": len(pairs),
            "matched_unique_controls": len(control_usage),
            "max_control_reuse": max(control_usage.values()),
            "effective_control_sample_size": control_ess,
            "treated_match_rate": match_rate,
            "complete_case_treated_match_rate": matched_t / sum(row["t"] for row in rows),
        },
        "balance": diagnostics,
        "quality": {
            "status": match_quality,
            "reasons": blocked + warnings,
            "smd_scale": "pooled_pre_match_population_sd",
            "non_finite_smd_after": [name for name, item in diagnostics.items()
                                     if not math.isfinite(item["smd_after"])],
            "baseline_exclusion_rate_by_treatment": baseline_loss_rates,
            "max_abs_smd_after": max_after,
            "balanced_at_0_10": max_after < 0.10,
            "match_rate_at_least_0_70": match_rate >= 0.70,
        },
    }
    matched_indices = {i for pair in pairs for i in pair[:2]}
    missing_matched_outcomes = Counter(str(rows[i]["t"]) for i in matched_indices if rows[i]["outcome"] is None)
    if not args.outcome_col:
        report["effect_status"] = "NOT_REQUESTED"
    elif match_quality != "PASS":
        report["effect_status"] = "WITHHELD_MATCH_QUALITY"
    elif missing_matched_outcomes:
        report["effect_status"] = "WITHHELD_MISSING_MATCHED_OUTCOMES"
    else:
        report["effect_status"] = "ESTIMATED"
        report["effect"] = estimate_att(rows, pairs)
    if args.outcome_col:
        report["missing_or_invalid_matched_outcomes_by_treatment"] = {
            group: missing_matched_outcomes[group] for group in ("0", "1")
        }

    return report, pairs, matched_indices


def write_results(rows, result, output_dir):
    report, pairs, matched_indices = result
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with open(output_dir / "matched_pairs.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["treated_user_id", "control_user_id", "distance_logit", "control_weight"])
        for ti, ci, distance, weight in pairs:
            writer.writerow([rows[ti]["id"], rows[ci]["id"], distance, weight])
    with open(output_dir / "scored_users.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["user_id", "treatment", "propensity_score", "in_common_support", "matched"])
        for i, row in enumerate(rows):
            writer.writerow([row["id"], row["t"], row["score"], int(row["in_support"]), int(i in matched_indices)])
    with open(output_dir / "report.json", "w", encoding="utf-8") as handle:
        json.dump(finite_json(report), handle, ensure_ascii=False, indent=2)
