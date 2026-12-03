#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Curve knee point detection.

Purpose: identify the point of greatest departure from a straight renewal
decay curve. This provides a candidate to review against the observed rate
changes and sample sizes.

Why this is a script rather than prose: a knee is an algorithm, not a narrative.
Reading the curve by eye is easily skewed by axis scaling, and different people
draw different conclusions. A single algorithm makes it reproducible.

Algorithm: maximum perpendicular distance from the chord (knee-point detection).
    Draw a straight line between the first and last point of the curve, then find
    the point on the curve with the greatest perpendicular distance to that line.
    That point is the knee candidate. A flat or linear curve has no candidate.

Usage:
    python3 curve_knee.py --input curve.json --x-col seq --y-col retention \
        --output knee.json

Input curve.json:
    {"points": [{"seq": 1, "retention": 1.0}, {"seq": 2, "retention": 0.62}, ...]}
    or a bare array:
    [{"seq": 1, "retention": 1.0}, ...]
"""

import argparse
import json
import math
import sys


def load_points(path, x_col, y_col):
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    if isinstance(payload, dict):
        raw = payload.get("points", [])
    else:
        raw = payload

    points = []
    for item in raw:
        if x_col not in item or y_col not in item:
            continue
        x_value = item[x_col]
        y_value = item[y_col]
        if x_value is None or y_value is None:
            continue
        points.append((float(x_value), float(y_value)))

    points.sort(key=lambda pair: pair[0])
    return points


def perpendicular_distance(point, start, end):
    """Perpendicular distance from the point to the line through start and end."""
    px, py = point
    x1, y1 = start
    x2, y2 = end

    dx = x2 - x1
    dy = y2 - y1
    denominator = math.hypot(dx, dy)
    if denominator == 0:
        return math.hypot(px - x1, py - y1)

    return abs(dy * (px - x1) - dx * (py - y1)) / denominator


def detect_knee(points):
    if len(points) < 3:
        return None, "点数不足（至少需要 3 个点）"

    if any(not math.isfinite(x) or not math.isfinite(y) for x, y in points):
        return None, "曲线包含非有限数值"
    if any(left[0] >= right[0] for left, right in zip(points, points[1:])):
        return None, "横轴值必须依次递增且不重复"

    start = points[0]
    end = points[-1]
    span = math.hypot(end[0] - start[0], end[1] - start[1])

    best_index = 0
    best_distance = -1.0
    for index in range(1, len(points) - 1):
        distance = perpendicular_distance(points[index], start, end)
        if distance > best_distance:
            best_distance = distance
            best_index = index

    # The tolerance absorbs floating-point roundoff on a straight line.
    if best_distance <= span * 1e-12:
        return None, "观测点位于同一直线上，没有检测到拐点"

    knee = points[best_index]
    confidence = best_distance / span

    return {
        "knee_x": knee[0],
        "knee_y": knee[1],
        "knee_index": best_index,
        "distance": best_distance,
        "confidence": round(confidence, 4),
        "method": "perpendicular_max_distance",
        "point_count": len(points),
    }, None


def main():
    parser = argparse.ArgumentParser(description="曲线拐点检测")
    parser.add_argument("--input", required=True)
    parser.add_argument("--x-col", dest="x_col", required=True)
    parser.add_argument("--y-col", dest="y_col", required=True)
    parser.add_argument("--output")
    args = parser.parse_args()

    points = load_points(args.input, args.x_col, args.y_col)
    knee, error = detect_knee(points)

    if error:
        payload = {"detected": False, "reason": error, "point_count": len(points)}
    else:
        payload = {"detected": True, "knee": knee}

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        print("拐点检测完成 -> {}".format(args.output))
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())
