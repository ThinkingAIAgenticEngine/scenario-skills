# Subscription Convention Divergence Point Option Library

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> **This is not a "dictionary of standard conventions", but a "library of divergence point options".**
>
> Subscription analysis has no standard convention — every customer's subscription business model is different, so the convention is necessarily different. The value of this document is that
> for every point where **divergence is inevitable**, it explains "why it diverges / what the common practices are / the impact of each practice on the analysis / how to ask the customer to confirm it".
>
> **This document contains no SQL implementation and presupposes no customer's field names.**
> Save the confirmed choices to `{{workspace_dir}}/conventions.json` and the resolved field mapping to `{{workspace_dir}}/project_mapping_resolved.md`.

---

## Divergence point index

| # | Divergence point | Affected scope | Confirmation strength |
|---|---|---|---|
| C1 | The semantics of "cancellation" | Active subscription count, cancellation count | Mandatory |
| C2 | The definition of "active subscription" | Core metrics | Mandatory |
| C3 | How states are divided | State distribution | Mandatory when the state model is ≥ three-state |
| C4 | Whether the trial period counts as an active subscription period | Conversion and active counts for customers with trials | Mandatory when there is a trial |
| C5 | cohort definition | All cohort-type analyses | Mandatory |
| C6 | How the population is segmented | The meaning of the "count" | When there are multiple tiers or a trial |
| C7 | Revenue convention | Net revenue / ARPU / ARPPU / LTV / ROI / payback | Required when reporting any net monetary metrics, including pure subscription |
| C8 | Renewal ordinal start point | Renewal retention curves | Confirm per source when doing renewal analysis |
| C9 | How the period is resolved | Expiry determination | Mandatory (contains technical traps) |
| C10 | How multiple products are aggregated | Cross-project analysis | When there are multiple projects |

---

## C1 The semantics of "cancellation"

**Why it diverges**: the user "tapping cancel" and the user "losing service" are not the same thing. Different Apps handle cancellation completely differently, and this difference cannot be seen in tracking — it is a business rule.

**Common practices**:

- **A. Immediate revocation** — the service is lost the moment the user cancels, and the active subscription count drops by 1 immediately
- **B. Access until period end** (the mainstream behavior of iOS / Google subscriptions) — cancelling only means "will not auto-renew"; the service continues until the end of the current period
- **C. Grace period** — after cancellation the user enters billing retry / a grace period, during which the subscription still counts as active; it truly lapses only when the retry fails

**Impact on analysis** (this is where things most easily go wrong):

| Practice | Consequence |
|---|---|
| When B is chosen | **Cancellations and active subscriptions can coexist** — the user has "cancelled" but is still inside the service period. In this case `active = total − cancelled` is **wrong**; the two numbers cannot be subtracted directly |
| When A is chosen | Cancellations and active subscriptions are mutually exclusive, so subtraction is valid |
| When C is chosen | An extra grace-period field or state is required; otherwise grace-period users are misjudged as lapsed and the active subscription count is understated |

**How to ask the customer**:

> Ask: "How long can the user continue using the service after cancelling?"
> [1] Immediate revocation — loses service on cancellation
> [2] Access until period end — service runs to the end of the current subscription period (App Store / Google Play default)
> [3] Grace period — a retry window after cancellation during which access continues

Confirm the entitlement end or effective access flag for the cycle where available. For grace-period access, verify the grace end or authoritative access flag at the observation point. Retain cancellation and access as separate results. When C2 is `not_expired`, a cancellation that preserves access may still count as active until that access ends. Missing access evidence is unknown.

**Symptoms of getting it wrong**:
- Treating B as A → cancellation counts are inflated and active subscriptions are understated; the user will notice "the backend still shows it as active, but the report says it was cancelled"
- Treating A as B → active subscriptions are inflated
- A derived metric goes negative (e.g. `total − active − cancelled < 0`) → almost certainly the cancellation semantics are wrong

---

## C2 The definition of "active subscription"

**Why it diverges**: "active" can mean three completely different things — "the user has not cancelled", "the service has not expired", "the money has arrived". And the choice of **as-of basis date** makes the same dataset produce completely different results.

**Common practices**:

- **A. Not cancelled** — counts as active as long as it was not cancelled (this includes "expired but not cancelled", which is common in auto-renewal failure scenarios)
- **B. Not expired** — the current time is still within the subscription period (closest to business intuition)
- **C. Paid and not refunded** — emphasizes revenue recognition; refunded ones do not count

**As-of basis date** (a second, orthogonal choice to the one above):

- **Basis = today** — "active subscription" is a current-state line that changes over time
- **Basis = observation point** — look at a snapshot of active subscriptions at some point in history

**Impact on analysis**:

| Choice | Consequence |
|---|---|
| Basis taken as "today" | When querying a historical range, "active subscription" approaches 0 (old cohorts expired long ago). This is not a bug, it is what the convention implies — but the customer will think data was lost |
| Basis taken as "observation point" | Historical snapshots become possible, but **future data must be truncated**, otherwise it is contaminated by events that happened after the observation point (see `anomaly_patterns.md` Pattern 1) |
| A chosen instead of B | Active subscriptions skew high, especially for products with a high auto-renewal failure rate |

**How to ask the customer**:

> Ask: "When you say 'active subscription', which of these do you mean?"
> [1] Not cancelled — ignores the expiry time
> [2] Still within the service period — not counted once expired (most commonly used)
> [3] Paid and not refunded — revenue is the criterion
>
> Follow-up (must ask): "When looking at historical data, should 'active subscription' be counted as of **today**, or as of **that point in time**?"

For `paid_not_refunded`, verify successful payment and refund evidence in the current subscription cycle, for example a confirmed success event or an authoritative flag. An active entitlement, a generic subscription action, or a zero amount cannot on its own establish payment. Set `C2_refund_history_complete: true` only when refund history for that cycle is confirmed complete through the observation point. Otherwise require explicit evidence of the cycle's refund status. Preserve unknowns when coverage or linkage is incomplete.

**Symptoms of getting it wrong**:
- Active subscriptions for a historical range are all 0 or close to 0 → most likely the basis was taken as "today", while the customer expected a historical snapshot
- The active subscription count is noticeably higher than the customer's backend → possibly "not cancelled" was used while the customer uses "not expired"

---

## C3 How states are divided

**Why it diverges**: not every customer needs a three-way split. Whether an "intermediate state" exists depends on the customer's billing handling mechanism.

**Common practices**:

- **A. Two-state** — active / inactive
- **B. Three-state** — active / intermediate state / cancelled (the intermediate state has many names: pending payment, billing retry, grace period, paused)
- **C. Multi-state** — includes grace period, billing retry, paused, downgrade, etc., and the assignment of each one must be defined

**Impact on analysis**:
- The assignment of the intermediate state determines whether it counts as "active" or as "churn". For the same group of users, counting it as active makes the renewal rate look good, while counting it as churn makes the churn rate look bad
- **The naming of the intermediate state differs completely between customers** — the actual enum values must be pulled to confirm it, and it must not be inferred from common sense

**How to ask the customer**:

> Ask: "What subscription states are there? How is each one counted?"
> Show the observed state or lifecycle evidence for each source, then confirm the corresponding business state.

For property-driven sources, show aggregate counts for each observed value. For split sources, show aggregate counts by role-bearing event and verify how the observed lifecycle actions and entitlement rules determine the business state. A current-state snapshot can assign a state such as paused independently of its access flag. It does not reset the billing period or prove a renewal or payment.

**Symptoms of getting it wrong**:
- Some users fall into an "unknown state", belonging neither to active nor to cancelled
- The user counts of the states do not sum to the total

---

## C4 Whether the trial period counts as an active subscription period

**Why it diverges**: during a free trial the user has not paid, but is indeed "currently using the service". Whether it counts as an "active subscription" depends on the purpose of the analysis — counting it is right for looking at service scale, not counting it is right for looking at revenue.

**Common practices**:

- **A. Counts** — the trial period is also a valid subscription period, and the user is in an "active" state
- **B. Does not count** — the subscription counts as active only after payment

**Impact on analysis**:

| Choice | Consequence |
|---|---|
| B chosen | **The entire trial period is missed.** Trials can usually also have their period resolved (trial SKUs often carry a period keyword), and recognizing only "paid/renewal" events excludes all users who are in a trial, so the active subscription count is substantially understated |
| A chosen | The active subscription count includes trial users, and this must be aligned with the purpose of the analysis (if the customer is asking "how many paying users do we have", this number cannot be used) |

**How to ask the customer**:

> Ask: "Do users during the free trial count as an 'active subscription'?"
> [1] Counts — the trial is also a valid subscription period
> [2] Does not count — only counts once paid

**Symptoms of getting it wrong**:
- The active subscription count is noticeably lower than the customer expects, and the gap is close to the number of trial users
- The numerator and denominator of the trial conversion rate do not line up

> ⚠️ Technical note: even if the customer chooses "counts", period resolution during the trial has a pitfall — trial SKUs often contain keywords like `week`/`month`, so if the period is inferred from keywords, the trial period is computed as 7 days/30 days instead of the actual trial days. **Trial period determination must come first** (see C9).

---

## C5 cohort definition

**Why it diverges**: the date by which "the same group of users" is grouped differs by team — the growth team looks at the registration date, the product team at first use, the monetization team at first subscription.

**Common practices**:

- **A. Registration date** — most commonly used for new-user quality analysis
- **B. First launch/install date** — aligned with channel attribution
- **C. First subscription date** — used for subscription conversion analysis (the denominator is subscribed users)
- **D. User tag** (e.g. a "first launch time" tag, materialized and refreshed daily by the platform) vs **E. Event stream `MIN`, computed by hand**

**Impact on analysis**:
- D and E **produce different results** — user tags are materialized under the platform's convention (including time zone and deduplication rules), while event stream `MIN` is something you computed yourself. In practice the difference can reach 20%, and **hand-computed event streams will never match the platform tag**
- Whether cohort A or C is chosen changes the meaning of the denominator of the "conversion rate"

**How to ask the customer**:

> Ask: "Should we group by registration date or by first subscription date?"
> And follow up: "Is there a user tag like 'first launch time' on the platform? If so, prefer the tag rather than hand-computing from the event stream."

**Symptoms of getting it wrong**:
- The self-computed cohort size does not match the platform tag size (off by dozens to hundreds)
- The grouping convention is inconsistent with the customer's existing reports and the numbers do not match

---

## C6 How the population is segmented

**Why it diverges**: the customer may have several subscription pipelines (with trial / without trial, different tiers, different periods), and user behavior differs greatly between pipelines, so computing them together lets them mask each other.

**Common practices**:

- **A. No segmentation** — all users computed together
- **B. Segment by trial or not** — compute conversion and renewal separately for the two pipelines
- **C. Segment by subscription tier** — compute Basic/Premium/Pro separately
- **D. Segment by period** — compute weekly/monthly/yearly separately

**Impact on analysis**:
- After segmentation the meaning of each "count" changes — **adding or subtracting directly across segments produces numbers with mismatched meanings**
- The conventions of the segments must be **independently self-consistent**: each segment must satisfy its own convention, and you cannot use A for one half and B for the other

**How to ask the customer**:

> Ask: "For the analysis, should we break it down by trial / tier / period?"
> If the customer chooses segmentation, follow up: "Is the convention the same inside each segment? For example, for those with a trial and those without, is the definition of 'active subscription' the same?"

**Symptoms of getting it wrong**:
- After segmentation, the sum of the segment sizes ≠ the total (which means the segments are not mutually exclusive or not complete)
- Adding the segment metrics together does not match the unsegmented figure, and the difference cannot be explained

---

## C7 Revenue convention

**Why it diverges**: between the user's payment and the company's actual revenue there is a pile of processing rules.

Confirm C7 whenever Chapter 5 or 6 reports a net amount or a ratio that depends on net revenue, including pure-subscription projects. Verify the basis of the recorded amounts and the refund coverage through the confirmed project fields and scoped aggregates. Have the user confirm the business treatment as part of Step 01. If the scope differs across products or sources, confirm each basis separately.

**Common practices**:

- **Revenue share ratio** — platform/channel commission (e.g. 30%); does the report use the amount before or after the revenue share
- **Refund handling** — `negative` when the recorded amount already reflects refunds, or `excluded` when independently verified refunds must be subtracted from the recorded amount
- **Tax and exchange rates** — tax-inclusive vs tax-exclusive; whether multiple currencies are converted to a single one
- **Subscription + IAP mixed** — whether to compute them separately

**Impact on analysis**:
- Before vs after revenue share directly affects the absolute level of LTV and ROI (on the order of 30%)
- Recording refunds as negative vs excluding them makes "cumulative revenue" differ noticeably on products with a high refund rate
- **Not splitting mixed monetization → ARPU/LTV are contaminated**, and the true performance of the subscription business cannot be seen

**How to ask the customer**:

> Ask: "Is revenue computed before or after the revenue share? What is the ratio?"
> Ask: "Does the revenue source already include refunds? If refunds are separate, how do we match them to the same cohort and observation window?"
> Ask: "Besides subscriptions, are there other forms of payment? Should they be computed separately?"

Record `C7_revenue_basis`, `C7_refund_handling`, and `C7_share_ratio` when the input is before share. Verify currency, tax basis when relevant, and refund timing. Mark dependent net metrics Data Missing when the basis or a required refund amount cannot be established. Zero refunds require verified source coverage.

**Symptoms of getting it wrong**:
- The LTV in the report differs from the customer's finance convention by a fixed ratio (usually the revenue share rate)
- Revenue rises instead of falling in months with a high refund rate (refunds were not deducted correctly)

---

## C8 Renewal ordinal start point

**Why it diverges**: when doing "retention by Nth renewal", what does "the 1st" refer to? Different tables and different people implement it differently.

**Common practices**:

- **A. Includes the first subscription** — the 1st = the first subscription (including trial-to-paid conversion), the 2nd = the first renewal
- **B. Excludes the first subscription** — the 1st = the first renewal

**Impact on analysis**:
- **Adding the two start points directly produces numbers with mismatched meanings**. For example, if the with-trial table uses A and the without-trial table uses B, adding their "1st" together mixes "first subscription" and "first renewal"
- The larger the ordinal, the smaller the effect (after the 10th they are basically the same), but **the first few differ enormously** — and the first few are exactly the focus of the analysis

**How to ask the customer**:

> For each source, ask whether the stored first ordinal means the first subscription or the first renewal. Confirm the cohort entry, source event and filter, and what identifies the subscription chain and duplicate actions. Verify the ordinal field against scoped counts when available.

Store a `C8_renewal_sources` entry keyed by the stable source ID recorded in the resolved mapping. Each entry identifies the source event or predicate, the cohort path, the chain and deduplication keys where applicable, and the verified ordinal field and convention. For verified chronological numbering, use `ordinal_field: null` and `includes_first: null` because the source has no stored ordinal origin. With distinct trial and direct-paid paths, confirm and record each source separately.

Older configurations can retain the scalar `C8_renewal_ordinal_includes_first` for one source or for sources with a verified shared convention. An explicit source map takes precedence. An unlisted source requires its own confirmation. After normalization, count the first actual renewal as ordinal 1 for every source.

**Symptoms of getting it wrong**:
- The renewal curves of the two pipelines have similar shapes but are shifted by one position overall
- The added-up figure matches neither of the pipelines viewed alone

---

## C9 How the period is resolved

**Why it diverges**: subscription period information may be hidden in the product identifier (SKU), may be a separate field, may only be inferable from a fixed number of days,
**or may be completely invisible in the data and known only to the business side**. This item contains both a business choice and technical traps.

**Business choices** (decided by the customer):

- **A. Infer from product identifier keywords** — the SKU contains keywords like `week`/`month`/`year`
- **B. There is a separate period field** — the event properties directly carry a period value
- **C. Specified directly by the business side** — the period is not visible in the data, but the business rule is explicit (e.g. "we only have monthly subscriptions")
- **D. Use explicitly confirmed fixed days per period** — a fallback for customers whose available evidence supports only a day count

**The difference between C and D (important, do not choose wrongly)**:

| Choice | What is specified | End-of-month behavior |
|---|---|---|
| **C specifying a natural period** | `week` / `month` / `quarter` / `year` | ✅ Correct: `01-31 + 1 month = 02-28` |
| **D fixed days** | `7 days` / `30 days` / `365 days` | ❌ **It drifts**: `01-31 + 30 days = 03-02` |

**As long as the business side can articulate the period, choose C rather than D.** Fixed days is used only when the business side cannot articulate it either.

**How to ask the customer**:

> Ask: "Where does the subscription period come from?"
> [1] SKU keyword — the product identifier contains a period keyword
> [2] Explicit field — the event properties contain a separate period field
> [3] Business rule — not visible in the data, but the business rule is explicit (**specified by you**)
> [4] Fixed days — nothing can be articulated, so it can only be inferred from a fixed number of days (**end-of-month will be computed wrongly, not recommended**)

When `[3]` is chosen, continue asking:

> Ask: "Is the period rule uniform globally, or specified per product?"
>
> Format: `<product identifier or *> → week | month | quarter | year` (fill in days separately for the trial)
>
> Examples:
> - `* → month` — everything is a monthly subscription
> - `com.app.premium.y → year` — this product is yearly, the rest are monthly
> - For the trial period, fill in the number of days separately, e.g. `3` days

When `[4]` is chosen, confirm the exact positive day count for each supported period. Use the confirmed SKU keywords to identify the period and apply the matching entry in `C9_fixed_days`. Explain the calendar drift before confirming the choice and document it in Chapter 7. For example, adding 30 days to January 31 gives March 2 in a non-leap year, while one calendar month gives February 28.

For trial subscriptions, confirm the raw status or split-event values and any SKU substrings that identify trials. Confirm the trial duration in days separately. A recognized trial with an unavailable duration has an unknown expiry.

**Technical traps** (common across customers, must be hard-coded):

| Trap | Consequence | Correct approach |
|---|---|---|
| **Hardcoding fixed days for a calendar period** | Month-end subscriptions drift | Use calendar arithmetic for natural periods and the confirmed day count when the customer explicitly selects `fixed_days` |
| **Trial period determination placed late** | Trial SKUs often contain `week`/`month` keywords and get captured first, computed as 7 days/30 days | **Trial period determination must come first** (determine the trial first, then the period keywords) |
| **Taking the "largest period" instead of "the period of the last behavior"** | When a user has switched periods, the validity period is overstated | Take the period corresponding to **the user's last subscription event**, not the historical maximum period |
| **Handling when the period cannot be resolved** | If users whose period fails to resolve are treated as 0, they are counted as expired | Unresolved ones should be marked "unknown" and counted separately; do not mix them into active or inactive |

**Symptoms of getting it wrong**:
- The expiry dates of end-of-month subscription users cluster at the start of the month (the typical fixed-days drift)
- The validity period of trial users is uniformly 7 days or 30 days (the trial period was captured by the period keyword)
- A group of users has an empty expiry time

---

## C10 How multiple products are aggregated

**Why it diverges**: the customer may have a multi-product matrix (several Apps sharing one analysis project), and there is great implementation variance in cross-product analysis.

**Common practices**:

- **A. Single project** — analyze only one project
- **B. Cross-project UNION** — merge and analyze multiple projects
- **C. Multiple products within one project** — distinguish them with a product dimension inside the same project

**Impact on analysis**:
- Across projects, **the event names, property names, and field structures of each project may all differ** — some projects have a certain property and some do not have it at all, and the UNION will raise unresolvable-field errors
- The **activation event name may differ** between projects (the same thing is named differently in different projects)
- The **data refresh cadence may be inconsistent** across projects — dates must be aligned before cross-project comparison, otherwise the most recent few days will be missing for some project
- The product dimension table may **duplicate the product list in code**, and changing one requires changing the other in sync

**How to ask the customer**:

> Ask: "Do you want to analyze a single product or all products?"
> If cross-project, follow up: "Are the subscription event names the same across projects? Is there any project missing certain properties?"

**Symptoms of getting it wrong**:
- A certain product is 0 or NULL on every metric
- The cross-project UNION raises a field-resolution error directly
- The most recent day or two of data is missing in a cross-project comparison

---

## How confirmation results are recorded

After Step 01 confirmation is complete, write the results into `{{workspace_dir}}/conventions.json`:

```json
{
  "C1_cancel_semantics": "immediate | until_period_end | grace_period",
  "C2_active_definition": "not_cancelled | not_expired | paid_not_refunded",
  "C2_as_of_basis": "today | observation_point",
  "C2_refund_history_complete": true,
  "C3_state_model": "two_state | three_state | multi_state",
  "C3_state_mapping": {"<enum value>": "active | intermediate | cancelled"},
  "C4_trial_counts_as_active": true,
  "C5_cohort_source": "user_tag | event_min",
  "C5_cohort_date_field": "<placeholder or field name>",
  "C6_segmentation": ["none | trial | tier | period"],
  "C7_revenue_basis": "before_share | after_share",
  "C7_share_ratio": 0.85,
  "C7_refund_handling": "negative | excluded",
  "C8_renewal_sources": {
    "<confirmed source ID>": {
      "event": "<verified event name>",
      "filter": null,
      "cohort_path": "<confirmed subscription entry path>",
      "chain_key": "<verified subscription identity>",
      "dedup_key": "<verified transaction or event key>",
      "ordinal_field": "<verified ordinal field>",
      "includes_first": true
    }
  },
  "C9_period_source": "sku_keyword | explicit_field | user_specified | fixed_days",
  "C9_period_keyword_map": {"week": "week", "month": "month"},
  "C9_period_field_map": {"P1W": "week", "P1M": "month"},
  "C9_period_map": {"<product identifier or *>": "week | month | quarter | year"},
  "C9_fixed_days": {"week": 7, "month": 30},
  "C9_trial_values": ["<confirmed trial status or event value>"],
  "C9_trial_sku_keywords": ["<confirmed trial substring>"],
  "C9_trial_days": 3,
  "C10_scope": "single_project | cross_project",
  "degraded_items": ["<items handled by common practice, which must be written into chapter 7 of the report>"]
}
```

Record the fields that apply to the selected C9 source. A paid period that fails the selected mapping has an unknown expiry.

| Source | Configuration |
|---|---|
| `sku_keyword` | `C9_period_keyword_map` maps literal SKU substrings to natural periods in evaluation order. When the stored SKU uses standard English period keywords, the built-in sequence is `week`, `month`, `quarter`, `year`, `annual`. Confirm this sequence or supply the matching rules. |
| `explicit_field` | Map the dedicated period property to the `period` alias and record raw value → natural period in `C9_period_field_map`. When the stored field already uses `week`, `month`, `quarter` or `year`, those canonical values can be used directly. |
| `user_specified` | `C9_period_map` is required. Match the exact SKU first, then the global `*` entry when present. Use natural periods as values. |
| `fixed_days` | `C9_fixed_days` is required. Map each observed period to its confirmed positive day count. The SKU keyword rules identify the period. |

Always record both trial marker arrays for new configurations. Use an empty array for an unused marker method. Set both to empty arrays for products without trials. Matching of trial values, period field values and keyword substrings is case-insensitive. When both trial arrays are absent in an older snapshot, the helper recognizes the original canonical trial markers. Expiry still requires a configured number of trial days.

For example, a monthly default with a yearly product and a confirmed 3-day trial can be recorded as:

```json
{
  "C9_period_source": "user_specified",
  "C9_period_map": {"*": "month", "com.app.premium.yearly": "year"},
  "C9_trial_values": ["trial_start"],
  "C9_trial_sku_keywords": [],
  "C9_trial_days": 3
}
```

**`degraded_items` is a hard requirement** — any item that could not be confirmed with the customer and was therefore handled by common practice must be listed here, and must appear verbatim in chapter 7 of the report, "Convention Notes and Data Boundaries".

**Never degrade silently.** After receiving the report the customer will certainly check the numbers against their own backend, so proactively disclosing the convention boundaries is the foundation of trust.
