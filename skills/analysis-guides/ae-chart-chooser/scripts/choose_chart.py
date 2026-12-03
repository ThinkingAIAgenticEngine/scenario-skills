#!/usr/bin/env python3
"""Chart Chooser: deterministic chart-type selection table.

Usage:
  python choose_chart.py --intent trend --data-type time_series --n-series 1 --n-points many
  python choose_chart.py --input selection.json

The decision is a pure lookup table: no network, no randomness, stdlib only.
Exit codes: 0 = SUCCESS, 1 = FATAL (invalid or missing input).
"""

import argparse
import json
import sys

from canonical_charts import CANONICAL_CHARTS

VALID_INTENTS = ("comparison", "trend", "composition", "distribution",
                 "relationship", "flow", "ranking")
VALID_DATA_TYPES = ("categorical", "time_series", "continuous")
VALID_SERIES = ("1", "2-3", "many")
VALID_POINTS = ("few", "medium", "many")
VALID_LABELS = ("short", "long")


def _result(primary, rationale, alternatives, warnings, intent, data_type,
            n_series, n_points, label_length):
    return {
        "status": "SUCCESS",
        "selection": {
            "intent": intent,
            "data_type": data_type,
            "n_series": n_series,
            "n_points": n_points,
            "label_length": label_length,
        },
        "primary": primary,
        "rationale": rationale,
        "alternatives": alternatives,
        "warnings": warnings,
    }


def _fatal(check, message):
    return {"status": "FATAL",
            "checks": [{"check": check, "status": "FATAL", "message": message}]}


def choose(intent, data_type, n_series, n_points, label_length="short"):
    """Return the chart recommendation for the given inputs."""
    if intent not in VALID_INTENTS:
        return _fatal("intent", "intent must be one of %s" % list(VALID_INTENTS))
    if data_type not in VALID_DATA_TYPES:
        return _fatal("data_type", "data_type must be one of %s" % list(VALID_DATA_TYPES))
    if n_series not in VALID_SERIES:
        return _fatal("n_series", "n_series must be one of %s" % list(VALID_SERIES))
    if n_points not in VALID_POINTS:
        return _fatal("n_points", "n_points must be one of %s" % list(VALID_POINTS))
    if label_length not in VALID_LABELS:
        return _fatal("label_length", "label_length must be one of %s" % list(VALID_LABELS))

    warnings = []

    # Trend: how a metric moves over time.
    if intent == "trend":
        if data_type != "time_series":
            warnings.append(
                "intent=trend but data_type=%s; trend charts assume time_series "
                "data on the x-axis." % data_type)
        if n_series == "1" and n_points == "few":
            primary = "column chart"
            rationale = ("Few time points (<8) read better as discrete columns, "
                         "so each period can be compared directly.")
            alternatives = ["line chart (if continuity matters more than per-point comparison)"]
        else:
            primary = "line chart"
            rationale = ("A line encodes continuous change over time and stays "
                         "readable across many points.")
            alternatives = ["area chart (to emphasize total magnitude, single series)"]
            if n_series == "many":
                warnings.append(
                    "Many series on one line chart overlap; prefer small "
                    "multiples or keep only the top few series.")

    # Comparison: magnitude across discrete categories.
    elif intent == "comparison":
        if n_points == "many" or label_length == "long":
            primary = "horizontal bar chart"
            rationale = ("Horizontal bars keep many categories or long labels "
                         "readable; the eye scans a vertical list easily.")
        else:
            primary = "column chart"
            rationale = ("Columns compare discrete category magnitudes directly; "
                         "the shared baseline makes differences obvious.")
        alternatives = ["horizontal bar chart", "dot plot"]

    # Ranking: ordered comparison.
    elif intent == "ranking":
        primary = "horizontal bar chart"
        rationale = ("Sorted horizontal bars (descending) make rank order "
                     "instantly readable even with long category names.")
        alternatives = ["column chart (sorted)", "table (when exact values matter)"]
        warnings.append("Always sort ranking bars; unordered bars hide the ranking.")

    # Composition: part-to-whole.
    elif intent == "composition":
        if data_type == "time_series":
            primary = "line chart" if n_series == "1" else "stacked area chart"
            rationale = "Show how a part's share or multiple component contributions change over time."
            warnings.append("Confirm the common whole and component definitions; a single pie cannot show change over time.")
        elif n_points == "few":
            primary = "pie chart"
            rationale = ("Pie/donut shows part-to-whole clearly for a small "
                         "number of slices (up to ~6).")
            warnings.append(
                "Beyond ~6 slices a pie is unreadable; switch to a bar chart.")
        else:
            primary = "stacked bar chart"
            rationale = ("Many parts are easier to compare in stacked bars than "
                         "in a pie, and the bar length carries the total.")
        alternatives = ["donut chart", "100% stacked bar chart", "treemap"]

    # Distribution: shape of a variable.
    elif intent == "distribution":
        if data_type != "continuous":
            warnings.append("Histogram/box recommendations assume numeric observations; clarify the measured variable, "
                            "or use bars for category frequencies.")
        if n_series == "1":
            primary = "histogram"
            rationale = ("A histogram shows the shape of a single continuous "
                         "variable (peaks, skew, spread).")
            alternatives = ["box plot", "density plot"]
        else:
            primary = "box plot"
            rationale = ("Box plots compare distributions across groups, "
                         "including median, spread, and outliers.")
            alternatives = ["violin plot", "ridgeline plot"]

    # Relationship: correlation between two variables.
    elif intent == "relationship":
        if data_type != "continuous":
            warnings.append("Scatter recommendations assume paired numeric values; confirm or clarify the X/Y variables.")
        if n_series == "many":
            primary = "scatter plot matrix"
            rationale = ("Many pairwise relationships are shown compactly in a "
                         "scatter plot matrix or a correlation heatmap.")
            alternatives = ["correlation heatmap"]
        else:
            primary = "scatter plot"
            rationale = ("A scatter plot reveals correlation between two "
                         "continuous variables.")
            alternatives = ["bubble chart (encode a third variable as point size)"]

    # Flow: stages and transitions.
    else:  # intent == "flow"
        primary = "funnel chart"
        rationale = ("A funnel shows a decreasing stage-to-stage conversion, "
                     "the common case for funnels.")
        alternatives = ["sankey diagram (many-to-many flows)"]

    return _result(primary, rationale, alternatives, warnings,
                   intent, data_type, n_series, n_points, label_length)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Deterministic chart-type chooser.")
    parser.add_argument("--intent", choices=VALID_INTENTS)
    parser.add_argument("--data-type", choices=VALID_DATA_TYPES)
    parser.add_argument("--n-series", choices=VALID_SERIES)
    parser.add_argument("--n-points", choices=VALID_POINTS)
    parser.add_argument("--label-length", choices=VALID_LABELS, default="short")
    parser.add_argument("--input", help="Path to a JSON file with the same keys.")
    args = parser.parse_args(argv)

    if args.input:
        with open(args.input, encoding="utf-8") as f:
            payload = json.load(f)
        intent = payload.get("intent")
        data_type = payload.get("data_type")
        n_series = payload.get("n_series")
        n_points = payload.get("n_points")
        label_length = payload.get("label_length", "short")
    else:
        intent, data_type = args.intent, args.data_type
        n_series, n_points = args.n_series, args.n_points
        label_length = args.label_length

    missing = [k for k, v in (("intent", intent), ("data_type", data_type),
                              ("n_series", n_series), ("n_points", n_points)) if v is None]
    if missing:
        print(json.dumps(_fatal("required_input",
                                "Missing required inputs: %s. Provide them, or ask "
                                "the user for the data's intent and shape." % missing),
                         ensure_ascii=False, indent=2))
        return 1

    result = choose(intent, data_type, n_series, n_points, label_length)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "SUCCESS" else 1


if __name__ == "__main__":
    sys.exit(main())
