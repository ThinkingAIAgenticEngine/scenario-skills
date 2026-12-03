# {App name} Subscription Business Analysis Report

> **Localization**: this template is authored in English and rendered into `{{output.language}}` at runtime. Every heading, table header, column label, judgment label, and body string below is a template source — localize all of them, and keep the **section numbers** (Chapter 1-8, §7.1-§7.4, §8.1-§8.3) unchanged so that cross-references resolve in any language.
>
> Analysis period: {start date} ~ {end date} | Data as of: {basis date} | Project: {project ID}
> Conventions applied: see Chapter 7 | Data completeness: {successful modules}/{total modules}

---

## Chapter 1 — Executive Summary

**Overall verdict: {🟢 Healthy / 🟡 Watch / 🔴 Critical}**

{3-4 key findings, each formatted as: symptom + specific number + implication}

1. **{finding title}** — {symptom description}, {key number}, {what it implies}
2. **{finding title}** — {symptom description}, {key number}, {what it implies}
3. **{finding title}** — {symptom description}, {key number}, {what it implies}

**Priority actions**

| Priority | Action | Expected impact | Verification metric |
|---|---|---|---|
| P0 | {specific action} | {approximate change if it works} | {how to confirm it took effect} |
| P1 | {specific action} | {approximate change if it works} | {how to confirm it took effect} |
| P2 | {specific action} | {approximate change if it works} | {how to confirm it took effect} |

> Rating criteria are in `methodology.md`. Do not rate groupings with an insufficient sample — label them `— insufficient sample (n=…)`.

---

## Chapter 2 — Subscription Scale and Structure

### 2.1 Core metrics

| Metric | Current period | Prior period | Change | Verdict |
|---|---|---|---|---|
| New subscriptions | {value} | {value} | {±%} | {🟢/🟡/🔴} |
| Active subscriptions | {value} | {value} | {±%} | {🟢/🟡/🔴} |
| Cancellations | {value} | {value} | {±%} | {🟢/🟡/🔴} |
| Trial conversion rate | {value} | {value} | {±pp} | {🟢/🟡/🔴} |

> The cancellation rate uses {new subscriptions / active subscriptions} as its denominator.

### 2.2 Trend

{Describe the scale trend over the last N periods; give a compact table or bullet points when the data supports it}

### 2.3 Subscription period mix

| Period | Share of subscriptions | Share of net subscription revenue | First-renewal rate among eligible users |
|---|---|---|---|
| {period label} | {subscription share} | {revenue share} | {first-renewal rate} |

{Repeat for the period rows available in the source steps, including any unclassified row}

**Reading**: {what the period mix says — for example, whether revenue depends too heavily on short periods, or whether the long-period share is too low}

---

## Chapter 3 — Conversion Funnel

### 3.1 Main chain

| Stage | Users | Stage conversion rate | Cumulative conversion rate |
|---|---|---|---|
| Activation | {value} | — | 100% |
| Trial | {value} | {%} | {%} |
| Paid | {value} | {%} | {%} |
| First renewal | {value} | {%} | {%} |

{Customers with no trial mechanism: remove the trial row and explain the removal immediately below}

### 3.2 Chain comparison

{If the customer has more than one path (with trial / without trial), list them separately and compare}

### 3.3 Stage with the heaviest drop-off

**{stage name}** converts at {value} and is the primary drop-off point. {State the hypothesized reason and how to verify it}

---

## Chapter 4 — Renewal and Churn

### 4.1 Nth-renewal retention

| Ordinal | Eligible users | Renewed users | Renewal rate |
|---|---|---|---|
| {renewal ordinal} | {eligible user count} | {renewed user count} | {renewal rate} |

{Repeat for the observed renewal ordinals using the rate supplied by Step 04}
> Source ordinal convention: {confirmed convention for each source}. The table starts at the first actual renewal.

### 4.2 Decay knee

{Knee candidate with its ordinal and supporting observations, or the reason no knee was detected}

### 4.3 Churn timing distribution

{Where churn concentrates — which window or which ordinal — and what that implies}

### 4.4 Subscription lifetime

Mean lifetime **{value}** periods, median **{value}** periods.

> {Note any right-censoring here}

---

## Chapter 5 — Revenue and Unit Economics

### 5.1 Revenue structure

| Revenue window | Amount | Per user |
|---|---|---|
| D0 | {value} | {value} |
| D1 | {value} | {value} |
| D3 | {value} | {value} |
| D7 | {value} | {value} |
| D30 | {value} | {value} |
| Cumulative | {value} | {value} |

> Revenue basis: {before / after revenue share}, share ratio {value}; refunds handled as {negative / excluded}.
> {Mixed-monetization customers: the split between subscription and other revenue is below}

### 5.2 Unit economics

| Metric | Value | Reference line | Verdict |
|---|---|---|---|
| ARPU | {value} | — | — |
| ARPPU | {value} | — | — |
| LTV | {value} | — | — |
| CAC | {value} | — | — |
| ROI | {value} | >1 | {🟢/🟡/🔴} |
| Payback period | {payback value and precision} | {confirmed payback reference line} | {🟢/🟡/🔴} |
| Refund rate | {value} | <5% | {🟢/🟡/🔴} |

> ARPU denominator: {active users / cohort users}; CAC denominator: {installs / activations / paying users}.
> Revenue basis: {before / after revenue share}, refunds {already included / excluded} — ARPU, LTV, and ROI **share one net-revenue basis**.
> Display a verified daily first crossing as an exact day. If earlier days are missing, display the first observed crossing as an upper bound. Use the confirmed payback threshold and show a verdict only when the observations support that comparison.

### 5.3 Unit economics verdict

{Whether ROI is sustainable; whether the payback period fits within cash-flow tolerance; which stage is the bottleneck}

---

## Chapter 6 — Channel Quality

### 6.1 Channel quality matrix

| Channel | Cost | Paying users | Conversion rate | Renewal rate | LTV | ROI | Payback period |
|---|---|---|---|---|---|---|---|
| {channel} | {value} | {value} | {%} | {%} | {value} | {value} | {payback value and precision} |
| … | … | … | … | … | … | … | … |

### 6.2 Channel verdict

- **Efficient channels**: {channel name} — {why}
- **Inefficient channels**: {channel name} — {why}
- **Recommended adjustment**: {budget allocation recommendation}

### 6.3 Data completeness comparison

| Channel | Self-reported value | Attributed value | Consistent |
|---|---|---|---|
| {channel} | {value} | {value} | {yes/no} |

{If any channel's feed was interrupted, state the missing period and its impact here}

---

## Chapter 7 — Conventions and Data Boundaries

> This chapter documents the conventions this analysis applied, so that comparing against the customer's own backend does not produce a misunderstanding.

### 7.1 Conventions applied

| Divergence point | Choice made | Notes |
|---|---|---|
| Semantics of "cancellation" | {immediate revocation / access until period end / grace period} | {effect on this metric} |
| Definition of "active subscription" | {not cancelled / not expired / paid and not refunded} | {judgment basis: today / observation point} |
| State partitioning | {two-state / three-state / multi-state} | {where intermediate states land} |
| Trial period counted as active | {yes / no} | — |
| Cohort definition | {registration date / first launch / first subscription} | {source: user tag / event stream} |
| Population segmentation | {none / by trial / by tier / by period} | — |
| Revenue basis | {before / after revenue share}, ratio {value} | Refunds as {negative / excluded} |
| Renewal ordinal origin | {confirmed convention for each source} | — |
| Period resolution method | {confirmed period resolution method} | — |
| Analysis scope | {single project / cross-project} | — |
| Output variant applied | {V1-V8, or "baseline"} | {the trigger that fired it} |

### 7.2 Items handled by common practice

{List the `degraded_items` from Step 01; write "none" if there are none}

{If any, explain each: which item, which common practice was applied, and what deviation it may introduce}

### 7.3 Known deviations and uncovered areas

- {Deviation 1: for example, "the cancellation rate uses a period-over-period convention and cannot be compared directly against the customer's backend cumulative convention"}
- {Uncovered area 1: for example, "one channel's data is missing for a period and was excluded from the comparison"}

### 7.4 Small-sample warnings

{List the groupings whose sample fell below the threshold, and note that their conclusions are indicative only}

---

## Chapter 8 — Appendix

### 8.1 Metric detail table

{The complete atomic field values behind each metric, so that every ratio can be recomputed by hand}

### 8.2 Data completeness

| Module | Status | Notes |
|---|---|---|
| 02 Subscription scale and structure | {success / missing} | {notes} |
| 03 Conversion funnel | {success / missing} | {notes} |
| 04 Renewal and churn | {success / missing} | {notes} |
| 05 Revenue and unit economics | {success / missing} | {notes} |
| 06 Channel quality | {success / missing} | {notes} |

**Data Missing list**: {itemize, with the reason each is missing}

### 8.3 Query log

{Time, range, and convention for each key query, so the analysis can be reproduced}

---

*This report was generated by ae-subscription-app-analytics. Every ratio in it can be recomputed from the atomic fields in 8.1.*
