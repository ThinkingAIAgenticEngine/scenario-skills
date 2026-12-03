# Subscription Analysis Methodology

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> This document defines **judgment criteria, causal logic and conclusion grading**. For how metrics are computed see `subscription_metric_definitions.md`;
> for how conventions are set see `subscription_conventions.md`; for how to investigate problems see `anomaly_patterns.md`.

---

## 1. Judgment Criteria

> ⚠️ All of the following are **adjustable defaults**. When the customer has an existing baseline, an industry benchmark or a historical level, **theirs takes precedence**.
> When the defaults are used, the report should state that these are generic reference lines, not that customer's assessment standard.
>
> **The single source of truth for the numbers is section 9 of `config/project_mapping.md`** —— this table is only a synonymous explanatory view. To change a threshold, change only that one place in `project_mapping.md`, to avoid drift between the two.

| Metric | Default threshold | Notes |
|---|---|---|
| Trial conversion rate | < 30% needs attention | Applies only to customers with a trial mechanism |
| First-period renewal rate | < 60% needs attention | Determines the bulk of LTV |
| Cancellation rate (period over period) | rising > 20% needs attention | Requires attribution |
| Refund rate | > 5% investigate | May be a mis-purchase or a mismatch with product expectations |
| Payback period | > 90 days needs attention, > 180 days unsustainable | Related to cash-flow tolerance |
| ROI | < 1 is a loss | More meaningful when viewed by channel |
| Small sample threshold | n < 30 | Group conclusions below this must be marked "insufficient sample" |

**A threshold is not a conclusion.** Crossing a threshold only means "worth looking at"; the real conclusion must combine trend, comparison and business context.

---

## 2. Causal Logic Between Metrics

When diagnosing, do not look at a single metric in isolation —— **it is the combination of metrics that tells the story**. Here are the common combination patterns:

| Combination | Meaning | Next step |
|---|---|---|
| Active subscriptions ↑, cancellation rate ↑ | New subscriptions are masking churn; poor growth quality | Look at new-subscription channel quality, look at churn timing |
| Active subscriptions flat, cancellation rate steady | Growth has peaked | Look at acquisition efficiency and trial conversion |
| ARPU ↓, ARPPU flat | Paid conversion rate falling (funnel problem) | Look at each step of the conversion funnel |
| ARPU ↓, ARPPU ↓ | Pricing or product-value problem | Look at the period structure, look at competitor pricing |
| High conversion rate + low renewal rate | Creative promise does not match the product; short-term numbers look good but long-term loses money | Look at LTV and payback for that channel |
| Low conversion rate + high renewal rate | Targeting is precise; the people who convert are the right ones | Consider scaling up |
| Trial conversion rate ↓ but renewal after payment normal | The problem is the trial experience, not product value | Look at trial duration and key behaviors within the trial period |
| High share of short periods + low short-period renewal rate | Revenue depends on continuous acquisition; structural risk | Guide upgrades to longer periods |

**Before drawing conclusions across metrics, first confirm their conventions are consistent** —— comparing metrics under different conventions produces false causation.

---

## 3. Industry Branches

The **technical conventions** of subscriptions (state machine, period parsing, renewal computation) are common across industries; what differs is **what drives renewal**, and that determines where the analysis should dig deeper.

| Industry | Core driver of renewal | Analysis focus | Suggested additional analysis |
|---|---|---|---|
| **Tools** | Feature usage frequency, how essential it is | activation → first core-feature use → renewal | Correlation between core-feature use and renewal |
| **Content** | Depth of content consumption, update cadence | content consumption volume → renewal | Relationship between content-consumption tiers and renewal rate |
| **Health** | Habit formation, reminder reach | usage continuity → renewal | Relationship between consecutive usage days and renewal rate |
| **Education** | Learning progress, goal attainment | course completion → renewal | Relationship between progress completion rate and renewal rate |
| **Other/Unknown** | — | Use the generic analysis framework | Use the combination patterns in §2 to locate the problem |

**How to use it**: after Step 01 identifies `{{project.industry}}`, add the corresponding supplementary analysis for that industry to the analysis in Step 04 (renewal and churn).

> If the customer belongs to an industry not in the table, just use the generic framework —— do not force-fit one industry's driver assumptions onto it.

---

## 4. Conclusion Grading

Mark every finding in the report with one of three levels:

| Level | Meaning | When to use |
|---|---|---|
| 🟢 Normal | Metric within a reasonable range, trend steady | No anomalous signal |
| 🟡 Needs attention | A threshold is touched, or the trend shows an unfavorable change | A clear signal but the impact is manageable |
| 🔴 Severe | Significant deviation, or broad impact | Needs priority handling |

**Grading must give its basis**; you cannot just mark a colour. Format:

```
🟡 Trial conversion rate 28.1%, below the healthy line of 30% (-1.9pp), and falling for 3 consecutive periods
```

**When the sample is insufficient, give no grade**, and mark `— insufficient sample (n=12)`. Giving a 🔴 grade based on 12 samples will mislead decisions.

---

## 5. From Finding to Action

The "action recommendations" in the report must satisfy three conditions, otherwise do not write them in:

1. **Actionable** —— a concrete action, not empty words like "optimize the conversion rate"
2. **Has an impact estimate** —— say roughly what change the improvement could bring (even if only an order of magnitude)
3. **Has a verification metric** —— say how to confirm the action took effect

Format:

| Priority | Action | Expected impact | Verification metric |
|---|---|---|---|
| P0 | Investigate the anomalous trial conversion in some channel | conversion +5pp → about $3.2K more monthly revenue | Trial conversion rate for that channel |

**Priority judgment**: impact scope x actionability. Something with large impact but not currently actionable is downgraded to P2 with the precondition stated.

---

## 6. Honesty Requirements

This is the bottom line for toB delivery:

- **If data is missing, say it is missing**, do not substitute 0 —— 0 will be read as "genuinely none"
- **If a convention is a degradation, say it is a degradation** —— write it into chapter 7 of the report
- **If the sample is insufficient, mark it** —— do not give strong conclusions based on a small sample
- **If a problem cannot be fixed on the analytics platform side, say so** —— state which side needs to cooperate
- **For anything uncertain, use "to be confirmed"** —— do not fill the gap with speculation

The customer will certainly compare the report's numbers against their own backend. **Volunteering the boundaries is far better than having them asked out of you.**
