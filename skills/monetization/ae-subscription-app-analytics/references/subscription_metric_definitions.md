# Subscription Analysis Metric Definitions

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> This document is the metric core of ae-subscription-app-analytics — **every metric uses the six-element template; each metric is a verifiable mathematical formula that binds to no tool and to no customer's field names.**
>
> For how data is actually fetched, see the tool adapter layer (loaded only when the corresponding tool is available). **This document depends on no specific tool.**
> For the **customer-side choices** of a convention, see `subscription_conventions.md`; this document gives only the **mathematical definition** of each metric, and which convention is used is decided by `conventions.json`.

---

## Table of Contents

| § | Metric | Owning Step | Domain |
|---|---|---|---|
| 1 | New subscription scale | 02 | Scale |
| 2 | Active subscription scale | 02 | Scale |
| 3 | Cancellation scale and cancellation rate | 02 | Scale |
| 4 | Subscription state distribution | 02 | Scale |
| 5 | Subscription period structure | 02 | Structure |
| 6 | Cohort size curve | 02 | Structure |
| 7 | Activation → trial conversion | 03 | Conversion |
| 8 | Trial → paid conversion | 03 | Conversion |
| 9 | Subscription conversion funnel | 03 | Conversion |
| 10 | Nth renewal retention | 04 | Renewal |
| 11 | Renewal decay curve and knee point | 04 | Renewal |
| 12 | Churn timing distribution | 04 | Churn |
| 13 | Subscription lifecycle length | 04 | Churn |
| 14 | Revenue structure and cumulative revenue | 05 | Revenue |
| 15 | ARPU / ARPPU | 05 | Revenue |
| 16 | LTV | 05 | Unit economics |
| 17 | CAC and payback period | 05 | Unit economics |
| 18 | ROI | 05 | Unit economics |
| 19 | Refund rate | 05 | Revenue |
| 20 | Channel quality comparison | 06 | Channel |

---

### 1. New subscription scale

- **Intent**: measure the acquisition capability of the subscription business; serves as the basis for scale trend and period-over-period analysis
- **Semantics**: new subscriptions = the deduplicated count of users who **produced their first subscription action** within the analysis window (first subscription or first trial, depending on the C6 segmentation convention). Grouped by cohort date
- **Input**: `{{event.subscription}}` or `{{event.subscribe_start}}`; `{{prop.sub_state}}` (used to filter the first subscription); `{{window.start}}`–`{{window.end}}`
- **Dimension**: by cohort date, by product, by channel, by country
- **Judgment**: a period-over-period decline >10% needs attention; 3 consecutive declining periods need attribution
- **Output**: daily/per-period new subscription count + period-over-period change + trend

> ⚠️ The determination of "first" must use the **user-level minimum time**, not the minimum time within the window. If a user already subscribed in a previous window and subscribes again in this window, that does not count as new.

### 2. Active subscription scale

- **Intent**: measure the subscription volume actually being served right now; the core indicator of business health
- **Semantics**: active subscriptions = the user count satisfying `{{conventions.C2_active_definition}}`, judged against `{{conventions.C2_as_of_basis}}`
  - definition = not cancelled (`not_cancelled`) → no cancellation record
  - definition = not expired (`not_expired`) → the expiry time of the last subscription action > the as-of basis
  - definition = paid and not refunded (`paid_not_refunded`) → has a payment record and no refund record
- **Input**: confirmed lifecycle events or authoritative state snapshot evidence, the applicable C1, C2, C4 and C9 choices, and `{{window.as_of}}`
- **Dimension**: by date, by product, by channel, by period type
- **Judgment**: judge it in combination with the cancellation rate — active subscriptions growing while the cancellation rate rises in parallel = new additions are masking churn; active subscriptions flat = growth has peaked
- **Output**: daily active subscription count + trend

> ⚠️ **The choice of the as-of date determines the result**: when the basis is "today", querying active subscriptions over a historical interval will approach 0 (old cohorts have expired) — this is how the convention works, not lost data, and it must be explained in the report.

### 3. Cancellation scale and cancellation rate

- **Intent**: measure churn intensity; the core input for renewal analysis
- **Semantics**:
  - cancellations = the deduplicated count of users whose cancellation actions satisfy `{{conventions.C1_cancel_semantics}}`
  - cancellation rate = cancellations ÷ base for the same period (choice of base, see Judgment)
- **Input**: `{{event.subscription}}` + `{{enum.cancel}}` (**including all spelling variants**)
- **Dimension**: by date, by product, by channel, by period type
- **Judgment**:
  - a period-over-period rise in the cancellation rate >20% needs attribution
  - **The choice of base causes a huge difference**: cancellations ÷ new subscriptions (new-addition quality) vs cancellations ÷ active subscriptions (overall churn) — the report must state which one was used
- **Output**: cancellation count and cancellation rate trend + period-over-period change

> ⚠️ **If C1 is set to "expires without renewal", cancellations and active subscriptions will coexist** (a user has cancelled but is still within the service period); the two must not be subtracted. In the report, "active" and "cancelled" are metrics under two independent conventions — do not derive one from the other by subtraction.

### 4. Subscription state distribution

- **Intent**: see clearly how subscription users are distributed across states and identify abnormal pile-ups
- **Semantics**: user count in each state ÷ total subscription users, with states divided according to `{{conventions.C3_state_model}}`
- **Input**: verified state values or verified lifecycle event names and their confirmed state mapping
- **Dimension**: by state, by date, by product
- **Judgment**:
  - `unknown` share >5% → detection is incomplete, go back to Step 01
  - an abnormal pile-up of intermediate states → the payment pipeline or billing retry has a problem
- **Output**: state distribution table + trend

> ⚠️ If the customer's convention contains an identity (such as `total = active + intermediate + cancelled`), it must be verified here; **when it does not hold, report the difference faithfully — do not fudge the numbers**.

### 5. Subscription period structure

- **Intent**: see clearly the period composition of revenue and users, and identify structural risk (such as over-reliance on short periods)
- **Semantics**: report subscription-count share, net subscription revenue share, and first-renewal rate among eligible users for each period. Each measure uses the numerator and denominator from its producing step.
- **Input**: `subscription_period_mix` from Step 02, `first_renewal_by_period` from Step 04, and `period_revenue_mix` from Step 05.
- **Dimension**: by confirmed period key (`week`, `month`, `quarter`, `year`, or `unknown`). Keep the grain and coverage of each source measure with the report row.
- **Judgment**:
  - an excessively high share of short periods (such as weekly subscriptions >70%) → revenue depends on continuous new-user acquisition, and revenue will fall fast once buying slows
  - an excessively low share of long periods → LTV is structurally suppressed; this is a clear optimization opportunity
- **Output**: period × subscription count/revenue share table + renewal rate comparison across periods

### 6. Cohort size curve

- **Intent**: observe how the size of users entering in different periods changes, to judge growth quality
- **Semantics**: group by the cohort date defined by `{{conventions.C5_cohort_source}}` and count the user count of each cohort
- **Input**: `{{tag.cohort_date}}` or `{{cohort.date_field}}`
- **Dimension**: by cohort date
- **Judgment**: a sudden drop in cohort size must be confirmed as either a real decline or a data stream outage (cross-check `anomaly_patterns.md` Pattern 6)
- **Output**: cohort size curve

> ⚠️ Computing it the hard way with the event stream `MIN` gives results **inconsistent** with platform user tags (measured divergence can reach 20%), and it will never match the tags. Prefer tags.

### 7. Activation → trial conversion

- **Intent**: measure the attractiveness of the trial mechanism; the first link of the paid funnel
- **Semantics**: trial conversion rate = users who produced a trial action ÷ activated users
- **Input**: `{{event.app_start}}`, `{{event.trial_start}}` or `{{enum.trial}}`
- **Dimension**: by date, by channel, by country, by version
- **Judgment**: below `{{threshold.trial_conversion_warning}}` needs attention; a >10pp difference across channels means the creative or landing page does not match the product
- **Output**: trial conversion rate + comparison by channel

### 8. Trial → paid conversion

- **Intent**: measure the real monetization efficiency of the trial mechanism; one of the single most critical metrics of a subscription business
- **Semantics**: trial conversion rate = users who paid after a trial ÷ trial users
- **Input**: `{{event.trial_start}}`, `{{event.subscription}}` + `{{enum.subscribe}}`
- **Dimension**: by trial start date cohort, by channel, by trial length
- **Judgment**:
  - below `{{threshold.trial_conversion_warning}}` needs attention
  - **must be read in association with trial length** — the conversion rates of a 7-day trial and a 3-day trial are not directly comparable
- **Output**: trial conversion rate + trend by cohort

> ⚠️ Distinguish "in trial" from "trial ended without paying" — the former should not be counted in the denominator, or should be labelled separately, otherwise the conversion rate of recent cohorts is systematically underestimated.

### 9. Subscription conversion funnel

- **Intent**: locate the link in the conversion chain with the most severe drop-off
- **Semantics**: an ordered funnel following the customer's actual chain, typically `activation → trial → paid → first renewal`; trial and no-trial cases need separate chains
- **Input**: the event corresponding to each link + `{{conventions.C6_segmentation}}`
- **Dimension**: by channel, by country, by version
- **Judgment**: find the link with the lowest conversion rate as the optimization priority; a single-link drop-off >50% needs a dedicated analysis
- **Output**: user count at each funnel link + per-link conversion rate + cumulative conversion rate

### 10. Nth renewal retention

- **Intent**: see clearly the law of renewal decay and forecast long-term retention
- **Semantics**: Nth renewal count is the number of distinct eligible users who completed the Nth actual renewal. Number actual renewals starting from 1 using the confirmed C8 convention for each source. Divide by cohort members eligible to reach that ordinal by the as-of date.
- **Input**: `{{event.subscription}}` + `{{enum.renew}}`
- **Dimension**: by ordinal N, by cohort, by period type
- **Judgment**: the decay from the 1st to the 2nd renewal is the most critical (it determines the bulk of LTV); a cliff in the decay curve means something is wrong with the experience or the pricing somewhere
- **Output**: ordinal × eligible and renewed user counts + retention curve

> ⚠️ **Ordinal starting-point trap**: if two chains do not share the same starting point (one includes the first subscription, the other does not), adding them directly yields numbers with inconsistent meaning. Normalize each source in the aggregate query and check the ordinal logic against a synthetic history with `renewal_ordinal.py`.

### 11. Renewal decay curve and knee point

- **Intent**: identify where a renewal curve departs most from a straight line.
- **Semantics**: apply `curve_knee.py` to the renewal ordinal and its rate from §10. Flat and linear curves have no candidate.
- **Input**: the output of §10
- **Dimension**: by period type, by channel
- **Judgment**: evaluate a candidate against observed adjacent rate changes, eligible counts, and observation coverage before drawing a retention conclusion.
- **Output**: candidate or reason no candidate was detected, with the curve.

### 12. Churn timing distribution

- **Intent**: locate the time points where churn concentrates, to guide the timing of retention efforts
- **Semantics**: bucket churned users by "time since last payment" or by "which period the churn occurred in" and count
- **Input**: cancellation/expiry events + subscription event times
- **Dimension**: bucketed by churn timing, by channel, by period type
- **Judgment**: churn concentrated in the first period → product value has not been delivered; concentrated at a particular period → a pricing or experience problem
- **Output**: churn timing distribution histogram

### 13. Subscription lifecycle length

- **Intent**: quantify the average survival time of subscription users; a direct input to LTV
- **Semantics**: lifecycle = the time from the first subscription to the final churn; users who have not churned are right-censored as "until now"
- **Input**: the subscription event sequence
- **Dimension**: by cohort, by channel, by period type
- **Judgment**: compare it with the period length — if the average lifecycle is only 1.2 periods, the vast majority of users churn right after the first period
- **Output**: average/median lifecycle + trend by cohort

> ⚠️ **Right censoring** exists (recent cohorts have not finished churning); when comparing across cohorts, this must be labelled, or the comparison must switch to a same-period comparison.

### 14. Revenue structure and cumulative revenue

- **Intent**: see clearly the composition of revenue and the quality of growth
- **Semantics**:
  - cumulative net revenue uses the confirmed C7 share and refund basis. For `excluded`, subtract refunds belonging to the same cohort and window. For `negative`, use the revenue value with those refunds already booked. Convert both amounts from before-share inputs with the same confirmed share ratio.
  - revenue windows cover cumulative N days after the confirmed cohort entry (commonly 0/1/3/7/30). Record cohort eligibility, dimensions, currency, and the refund time basis for each window.
- **Input**: `{{prop.amount}}`, `{{prop.currency}}`, subscription and refund events
- **Dimension**: by revenue window, by period type, by channel
- **Judgment**: an excessively high D0 revenue share means revenue depends on the first period; sustained D30 revenue growth means renewals are healthy
- **Output**: cumulative revenue table for each window + trend

> ⚠️ Hybrid-monetization customers must **separate subscription revenue from other in-app purchases**, otherwise LTV and ARPU are contaminated.

### 15. ARPU / ARPPU

- **Intent**: measure average user value; the foundation of unit economics
- **Semantics**:
  - ARPU = total revenue ÷ active users (or cohort users, must be stated)
  - ARPPU = total revenue ÷ paying users
- **Input**: the revenue of §14 + user counts
- **Dimension**: by date, by channel, by period type
- **Judgment**: ARPU falling while ARPPU is stable → paid conversion is falling (a funnel problem); both falling together → a pricing or product-value problem
- **Output**: ARPU / ARPPU trend

### 16. LTV

- **Intent**: forecast long-term user value; the core input to buying decisions
- **Semantics**: LTV(n) = the cumulative revenue per user of cohort users within n days after registration; long-term LTV can be extrapolated with the renewal decay curve
- **Input**: the cumulative revenue of §14 + cohort user count
- **Dimension**: by cohort, by channel, by period type
- **Judgment**: the ratio of LTV to CAC determines whether buying is sustainable (see §18)
- **Output**: LTV curve (by day) + LTV comparison by channel

Fetch cumulative revenue and cohort counts from the platform `revenue` model where it returns the required inputs. Calculate reported LTV from the matching window's net revenue and cohort count. Platform LTV can cross-check a result when the returned share, refunds, population, and observation window match.

### 17. CAC and payback period

- **Intent**: measure acquisition efficiency and the speed of capital recoupment
- **Semantics**:
  - CAC = ad spend ÷ acquired users (the convention of the acquired-user count must be stated: installs / activations / paying users)
  - payback period = first day when the same-population cumulative net LTV reaches CAC when observations cover each prior day. Combine all verified window and curve observations. With earlier gaps, report the first observed crossing as an upper bound
- **Input**: `{{event.ad_cost}}`, `{{cost.field}}`, the LTV curve
- **Dimension**: by channel, by campaign, by country
- **Judgment**: a payback period > `{{threshold.payback_days_warning}}` days needs attention; >180 days is usually unsustainable
- **Output**: CAC + payback period + comparison by channel

Match the attribution rules, acquired entity and membership, acquisition date range, grouping and currency before comparing LTV to CAC. Use a complete net revenue curve from D0 through the first recovery day for an exact result. A sparse curve or a D30-only result is an approximate observation.

### 18. ROI

- **Intent**: judge comprehensively whether ad buying is profitable
- **Semantics**: ROI(n) = cumulative net revenue through Dn ÷ acquisition cost for the same acquired population. With a shared population denominator this equals LTV(n) ÷ CAC.
- **Input**: the LTV of §16 + the CAC of §17
- **Dimension**: by channel, by campaign, by country, by day window
- **Judgment**: ROI < 1 means a loss; the ROI difference across channels is the basis for budget allocation
- **Output**: ROI curve + ROI comparison by channel

Use the matched atomic values for the reported ROI. The revenue model's `roi` can cross-check the result when its revenue and cost definitions match, including a supplied `cost_metric`. Report Data Missing when alignment or a required value cannot be verified.

### 19. Refund rate

- **Intent**: measure revenue quality and user satisfaction
- **Semantics**: refund rate = refund orders ÷ paid orders, or refund amount ÷ revenue before refunds. Use the same currency and share basis for both amounts.
- **Input**: `{{enum.refund}}` + subscription events
- **Dimension**: by date, by product, by channel
- **Judgment**: a refund rate >5% needs investigation (possibly mistaken purchases, features not meeting expectations, or a payment experience problem)
- **Output**: refund rate trend + comparison by channel

### 20. Channel quality comparison

- **Intent**: identify high-quality channels and guide budget allocation
- **Semantics**: a comprehensive comparison matrix grouped by channel — conversion rate, renewal rate, LTV, ROI, payback period
- **Input**: `{{prop.channel}}` + each of the metrics above
- **Dimension**: by channel × country × campaign
- **Judgment**:
  - high conversion but low renewal → the creative promise does not match the product; short-term numbers look good but the long term loses money
  - low conversion but high renewal → precise targeting; scaling up can be considered
- **Output**: channel quality matrix + ranking

Output the channel self-reported value and the attribution value side by side. Track coverage for each source, retain unknown values as `null`, and exclude incomplete channel metrics from rankings or budget judgments.

---

## Handling Principles for Ratio Metrics

Fetch atomic fields for the report and compute each ratio from the applicable inputs. Platform ratios with verified matching definitions can be used to cross-check the report.

Reason: a convention may change with the result of customer confirmation (for example, after C1 is changed to "expires without renewal", the base definition of the cancellation rate changes). Hardcoding a ratio into SQL means every convention change requires a SQL change, which is easy to miss and leads to inconsistent metrics.

Therefore:
- Fetch the atomic counts, amounts, and costs in the applicable scope.
- Compute and persist ratios in the producing step with their numerator, denominator, and eligibility rules. Use `unit_economics.py` for financial ratios.
- Render those outputs in Step 07 and retain the atomic fields in the appendix for verification.

### Atomic field contract (the interface between scripts and data fetching)

Use the exact field names below. An unknown or unavailable metric input is `null`. Carry each `null` reason into the step result and mark the affected report value Data Missing.

| Key name | Meaning | Convention source | Producing step |
|---|---|---|---|
| `revenue_basis` | `before_share` / `after_share` | C7 | 05 |
| `share_ratio` | the share actually received (e.g. `0.85`) | C7 | 05 |
| `refund_handling` | `negative` / `excluded` | C7 | 05 |
| `revenue_total` | subscription revenue (**same convention as `revenue_dN`**) | §14 | 05 |
| `refund_amount` | nonnegative total refund amount for the same scope and share basis as `revenue_total` | §19 | 05 |
| `revenue_d0` / `revenue_d1` / `revenue_d3` / `revenue_d7` / `revenue_d30` | cumulative revenue through each observation day | §14 | 05 |
| `refund_d0` / `refund_d1` / `refund_d3` / `refund_d7` / `refund_d30` | nonnegative cumulative refunds for the corresponding revenue window. Required for that window when `refund_handling=excluded` | §14 §19 | 05 |
| `revenue_curve` | optional daily cumulative amounts such as `[{"day":0,"revenue":8,"refund":2}]`. Use the C7 inputs and supply the independently verified `ltv_curve_scope` | §16 §17 | 05 |
| `ltv_curve` | optional existing curve `[{"day":0,"ltv":0.3}]` after share and refunds | §16 §17 | 05 |
| `ltv_curve_scope` | independently verified scope of `revenue_curve` or `ltv_curve`, using the same keys and definition as `cohort_scope` | §16 §17 | 05 |
| `paying_users` | paying users for the revenue in the same scope. Required for a paying-user acquisition cohort | §15 §17 | 05 |
| `active_users` | active users in the same scope as `revenue_total` | §15 | 02 / 05 |
| `cohort_users` | number of users in the cohort used by all window revenue and curve inputs | §6 §15 | 02 / 05 |
| `install_count` / `activation_count` | acquired users according to the confirmed install or activation basis | §17 | 05 |
| `acquisition_basis` | `install`, `activation`, or `paying` for matched CAC, ROI, and payback | §17 | 05 |
| `cohort_scope` / `cost_scope` | equal nonempty scope identifiers after verifying independently that both inputs cover the same project, acquired entity/population, attribution, acquisition dates/time zone, dimensions, and currency | §17 §18 | 05 |
| `ad_cost` | ad spend for `cost_scope` | §17 | 05 |
| `cancelled` | cancellation count | §3 | 02 |
| `paid_orders` | paid order count | §19 | 05 |
| `refund_orders` | refund order count | §19 | 05 |

Another group of count metrics used by `consistency_check.py`: `total` / `active` / `intermediate` / `cancelled`
(when the key names differ, declare the mapping in `metric_keys` of `conventions.json`).

Use the same confirmed population for the complete window series and daily curve. Verify the cohort membership before assigning the scope identifiers and confirm that `cohort_users` matches the count field selected by `acquisition_basis`. Use observed zeros for refunds or measures only after confirming source coverage. `cac_aligned` and `roi_dN` are the matched report results. The legacy `roi_d30_by_install` reads the matched D30 result for the install basis.
