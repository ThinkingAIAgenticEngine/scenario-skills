#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Renewal ordinal normalization.

Why this exists: different pipelines / different tables may define the starting
point of "the Nth renewal" inconsistently --
    pipeline A: Nth = the Nth renewal event (excluding the first subscription)
    pipeline B: Nth = the Nth subscription event (including the first subscription)
Adding the two "1st" values directly mixes "first subscription" with "first
renewal" and produces a number whose meaning is not uniform.

The effect of the ordinal starting point is **largest in the first few ordinals**,
and the first few are exactly where the analysis focuses (the 1st -> 2nd renewal
drives the bulk of LTV).

Usage:
    python3 renewal_ordinal.py --events events.json \
        --includes-first true --output ordinal.json

Input events.json (complete, deduplicated histories with canonical event types):
    {
      "user_1": [
        {"time": "2026-01-01 10:00:00", "type": "subscribe"},
        {"time": "2026-01-08 10:00:00", "type": "renew"},
        {"time": "2026-01-15 10:00:00", "type": "renew"}
      ],
      ...
    }

--includes-first states whether this data source's "1st" already includes the
first subscription event. The output is uniformly in the "Nth renewal event"
convention (excluding the first subscription). raw_ordinal expresses the
reconstructed position under the declared source convention.
"""

import argparse
import json
import sys

SUBSCRIBE_TYPES = {"subscribe", "trial", "try", "start", "new"}
RENEW_TYPES = {"renew", "renewal", "resubscribe", "extend", "repeat_purchase"}


def normalize_user(events, includes_first):
    """Normalize one user's event sequence into renewal ordinals.

    includes_first=True  -> the raw 1st is the first subscription, so renewals start at 2
    includes_first=False -> the raw 1st is already the first renewal
    """
    ordered = sorted(events, key=lambda item: item.get("time", ""))
    result = []
    renewal_index = 0
    has_first_subscribe = False

    for event in ordered:
        event_type = (event.get("type") or "").lower()
        raw_ordinal = None
        renewal_ordinal = None
        role = "other"

        if event_type in SUBSCRIBE_TYPES and not has_first_subscribe:
            has_first_subscribe = True
            if includes_first:
                raw_ordinal = 1
                role = "first_subscribe"
            else:
                role = "first_subscribe_not_in_scope"
        elif event_type in RENEW_TYPES:
            renewal_index += 1
            renewal_ordinal = renewal_index
            raw_ordinal = renewal_index + int(includes_first)
            role = "renewal"

        result.append({
            "time": event.get("time"),
            "type": event_type,
            "raw_ordinal": raw_ordinal,
            "renewal_ordinal": renewal_ordinal,
            "role": role,
        })

    return {
        "events": result,
        "renewal_count": renewal_index,
        "has_first_subscribe": has_first_subscribe,
    }


def main():
    parser = argparse.ArgumentParser(description="续费序号归一")
    parser.add_argument("--events", required=True)
    parser.add_argument(
        "--includes-first",
        dest="includes_first",
        required=True,
        choices=["true", "false"],
        help="该数据源的「第 1 次」是否包含首次订阅",
    )
    parser.add_argument("--output")
    args = parser.parse_args()

    with open(args.events, "r", encoding="utf-8") as handle:
        users = json.load(handle)

    includes_first = args.includes_first == "true"

    normalized = {}
    ordinal_distribution = {}
    for user_id, events in users.items():
        outcome = normalize_user(events, includes_first)
        normalized[user_id] = outcome
        for event in outcome["events"]:
            ordinal = event.get("renewal_ordinal")
            if ordinal is not None:
                ordinal_distribution[ordinal] = ordinal_distribution.get(ordinal, 0) + 1

    payload = {
        "source_includes_first": includes_first,
        "output_convention": "第 N 次续费事件（不含首次订阅）",
        "normalized": normalized,
        "ordinal_distribution": {
            str(key): ordinal_distribution[key] for key in sorted(ordinal_distribution)
        },
        "note": (
            "跨链路合并前，必须确认所有链路都已归一到同一序号口径。"
            "序号起点的影响在前几次最大 —— 而前几次恰恰是分析重点。"
        ),
    }

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        print("已归一 {} 个用户的续费序号 -> {}".format(len(normalized), args.output))
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())
