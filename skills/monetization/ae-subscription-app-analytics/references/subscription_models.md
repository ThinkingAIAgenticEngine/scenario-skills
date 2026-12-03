# Subscription Model Taxonomy and Detection

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> This document defines the **model taxonomy** for subscription businesses and the **detection method**.
> The very first thing Step 01 does is identify which model class the customer belongs to — the model determines which convention divergence points must be confirmed later.
>
> **This document does not presuppose any customer's tracking structure.** All descriptions are at the level of business concepts.

---

## Step 0: Prerequisite check — is this a "recurring subscription"?

**Before identifying the model, first confirm that this project falls within the scope of this skill.**

This skill analyzes **recurring subscriptions**: users pay periodically by week/month/year, and the service continues until the end of the current period.

### Necessary characteristics (at least two of the three must hold)

| Characteristic | How to judge |
|---|---|
| **Has a period concept** | The product identifier contains a period keyword (week/month/year), or there is a separate period field, or the subscription length is a fixed value (7/30/90/365 days) |
| **Has subscription state events** | At least two of "subscribe / renew / cancel" exist as events or as state values |
| **Periodic charging** | The same user's payment amounts show a **repeating fixed-value** pattern (rather than one-off, varying amounts) |

### Common non-applicable forms

| Form | Characteristics | Typical examples |
|---|---|---|
| **Content purchase model** | Buy by the book or by the play, products are priced individually | A reading App's "subscribe to a certain book" (following updates), single-track purchase, single-course purchase |
| **Consumable top-up** | Spending virtual currency / points | Coin top-up, points redemption, credit spending |
| **One-time buyout** | Pay once, use permanently | Buyout-model tools |
| **Pure ad monetization (IAA)** | No payment, relies on ads | Switch to `puzzle-iaa-analytics` |

> ⚠️ **The word "subscription" is extremely easy to confuse in Chinese-language contexts.** In a reading App, "subscription" often means "subscribe to this book's updates" (following),
> which is a content purchase, not a periodic payment. The criterion is **whether there is a period and periodic charging**, not whether the event name contains "subscribe".

### How to decide (in order)

1. Look at whether the **properties** of subscription-related events contain period information → if not, it is highly suspect
2. Look at the **amount distribution** of payment events → varying one-off amounts = purchase; repeating fixed values = subscription
3. Look at whether there are **renewal / cancellation** events or states → if entirely absent, it is not a subscription

### Handling the verdict

```
[1] Yes — it is a recurring subscription, continue to 1.2 model identification
[2] No — it is not (content purchase / consumable / buyout), exit this skill
[3] Unsure — not certain, list the observed evidence and let the user confirm
```

When `[2]` is selected: explain the basis for the judgment (what was observed), and recommend switching to `ae-analysis` for general analysis.
**Do not force the subscription framework onto it.**

> **Why this step matters**: if the project is not a recurring subscription, applying the subscription analysis framework will produce a
> **report that looks complete but is entirely meaningless** — for example, treating "per-book purchase" as "subscription conversion",
> or treating "coin consumption" as "renewal". This class of error is very hard to catch before the report is delivered.

---

## Why the model must be identified first

Subscription analysis has no "standard convention", only "the customer's convention". And the customer's convention is not random — it is determined by **the customer's subscription business model**.

For the same question, "how is an active subscription counted?", the answers are completely different:

- A customer with **no trial, a single period, two states** → active = not expired, expressible in two sentences
- A customer with **a free trial, multiple tiers, and a grace period** → first split the trial/paid pipelines, then decide whether the grace period counts as active; the convention is far more complex

**Therefore: identify the model first → then use it to determine which convention divergence points need confirmation → only then pull data.**

Skipping identification and applying a ready-made convention is the most common way this kind of analysis goes wrong.

---

## Five identification dimensions

### Dimension 1: Subscription shape

| Value | Meaning | Impact on analysis |
|---|---|---|
| **Pure subscription** | All revenue comes from subscriptions | Revenue analysis focuses on subscriptions; metric conventions are simple |
| **Subscription + one-time IAP mixed** | Besides subscriptions there are buyout-style in-app purchases | **The two revenue types must be split apart**, otherwise ARPU/LTV are contaminated; the definition of "paying user" must also be distinguished |
| **Consumable subscription** | The subscription provides a per-use quota (e.g. N times per month) | "Active subscription" no longer equals "able to generate revenue"; the quota consumption rate must be examined |
| **Buyout + subscription upgrade** | After a one-time buyout, a subscription can optionally unlock more | There is a conversion path of "buyout user → subscription"; the funnel must include buyout |
| **Subscription + ads** | Subscription removes ads; non-subscribers see ads | Revenue must combine ads and subscriptions to compute total LTV, and must account for "ad revenue lost after subscribing" |

**How to detect**: pull the list of payment-related events and check whether there are payment events other than subscription events; check whether the amount distribution contains a large number of transactions that are non-periodic and non-fixed-value.

### Dimension 2: Trial mechanism

| Value | Meaning | Impact on analysis |
|---|---|---|
| **No trial** | Subscribe and pay directly | The conversion funnel is short; no trial-related conventions |
| **Free trial (card required)** | Auto-converts to paid after N days | **Whether the trial period counts as an active subscription** becomes the key divergence; trial conversion rate is the core metric |
| **Free trial (no card required)** | The user must actively pay when the trial ends | Conversion rate is naturally lower; "in trial" and "trial ended without paying" must be separated |
| **Introductory discount** | Low price for the first period, then back to full price | First-period revenue cannot represent normal-period revenue; LTV must be extrapolated at the normal price |
| **Trial + discount combined** | The first period after the trial is also discounted | The most complex revenue convention; the price of each stage must be made explicit |

**How to detect**: check whether the product identifier (SKU) contains a trial-type suffix or marker; check whether the event type enum contains trial-related values; check whether the same user's payment event amounts show a "0 first, then normal" or "low first, then normal" pattern.

### Dimension 3: Subscription tier and period

| Value | Meaning | Impact on analysis |
|---|---|---|
| **Single tier, single period** | Only one kind of subscription | The simplest convention |
| **Single tier, multiple periods** | The same entitlement, available weekly/monthly/yearly | The period structure itself is an object of analysis (it is a common problem that yearly subscriptions have high LTV but a low share) |
| **Multiple tiers, multiple periods** | Basic/Premium/Pro × multiple periods | **Population segmentation** becomes mandatory: renewal rates and LTV of different tiers must not be computed together |

**How to detect**: pull the value distribution of the product identifier and see how many tiers and how many periods there are.

### Dimension 4: Event structure

This is a difference at the **technical implementation level**, and it directly determines how the state machine is written.

| Value | Meaning | Impact on analysis |
|---|---|---|
| **Single event + type property** | One subscription event with a verified discriminator for its roles | Aggregate by exact discriminator and map values to lifecycle roles |
| **Multiple split events** | Event names identify actions such as subscription start, renewal, or cancellation | Aggregate by verified event name and map each event to its role. A state property is optional. |
| **State snapshot events** | A property reports the current business state at an observation timestamp | Aggregate observed state values. Use confirmed entitlement fields for access; separate evidence is required for payment or renewal. |
| **Hybrid** | Some sources encode roles in event names and others in properties | Classify each source separately, then combine mapped evidence in the confirmed subscription chain |

**How to detect**: inspect the resolved event definitions, properties, and scoped aggregate counts. Event count and naming suggest candidates. Confirm whether the source records lifecycle actions or snapshots and how it distinguishes them.

### Dimension 5: State model

| Value | Meaning | Impact on analysis |
|---|---|---|
| **Two-state** | Active / inactive | The simplest convention |
| **Three-state** | Active / intermediate state / cancelled | The naming and determination of the intermediate state must be confirmed (pending payment, billing retry, grace period…) |
| **Multi-state** | Includes grace period, billing retry, pause, downgrade, etc. | The assignment of every state must be confirmed; whether the grace period counts as active is the key divergence |

**How to detect**: for a property-driven source, aggregate actual discriminator or state values. For a split source, aggregate verified lifecycle events and use confirmed entitlement rules and any available state evidence. Classify the confirmed business states after mapping spelling variants and actions. The number of raw actions or values does not by itself establish how many business states exist.

---

## Model profile card

Build the five-dimension profile in memory during discovery. After the Step 01 summary confirmation, write it to `{{workspace_dir}}/project_profile.json`:

```json
{
  "subscription_shape": "pure_subscription | mixed_iap | consumable | buyout_upgrade | with_ads",
  "trial_model": "none | free_trial_bound_card | free_trial_unbound | intro_discount | trial_plus_discount",
  "tier_model": "single_tier_single_period | single_tier_multi_period | multi_tier_multi_period",
  "event_structure": "single_event_with_type | multi_event | state_snapshot | hybrid",
  "state_model": "two_state | three_state | multi_state",
  "detected_from": {
    "subscription_events": ["<detected event names>"],
    "state_evidence": [
      {"event": "<verified source>", "state_value": null, "lifecycle_role": "renew", "count": 42}
    ],
    "sku_values_sample": ["<sample SKU values>"],
    "periods_found": ["week", "month", "year"]
  }
}
```

`detected_from` preserves scoped aggregates and the resolved evidence behind the model. For a split source without a state property, `state_value: null` means the event name supplies the lifecycle role. For property-driven sources, keep each observed value and account for missing values in the aggregate. Record snapshot state separately from the lifecycle role where available.

---

## Model → divergence points to confirm

**This table determines which questions Step 01 must ask.** Not every customer is asked all ten divergence points — on-site time is precious, so ask only about what this customer will actually run into.

| Model characteristic | Divergence points triggered for confirmation |
|---|---|
| Any customer (baseline items) | **C1** cancellation semantics, **C2** definition of active subscription, **C5** cohort definition, **C9** period resolution method |
| State model ≥ three-state or a mapped snapshot | **C3** how observed state values or lifecycle evidence map to business states |
| Has a trial (any form) | **C4** whether the trial period counts as an active subscription period |
| Multiple tiers, or has a trial (pipelines must be split) | **C6** how to segment the population |
| Reporting net revenue, ARPU, ARPPU, LTV, ROI or payback (including pure subscription) | **C7** share, refunds and currency in each monetary scope. Confirm the revenue split for mixed monetization. |
| Doing renewal analysis (used in Step 04) | **C8** source-specific renewal ordinal, cohort path and subscription identity evidence |
| Multi-project / multi-product | **C10** how to aggregate multiple products |

> C1, C2, C5, and C9 are baseline requirements. Select the additional items using the model and the metrics being reported.

---

## Identification flow (Step 01, segment 1.1)

```
1. Pull the list of subscription-related events (search by the keywords in concept_candidates.md)
   ↓
2. Determine the "event structure" (Dimension 4): how many events? Are there state snapshot characteristics?
   ↓
3. Aggregate scoped event or property evidence according to the source structure → confirm the "state model" (Dimension 5)
   ↓
4. Pull the value distribution of the product identifier → determine "tier and period" (Dimension 3)
5. Pull trial-related markers/suffixes → determine the "trial mechanism" (Dimension 2)
6. Pull the full list of payment events → determine the "subscription shape" (Dimension 1)
   ↓
7. Assemble the model profile card and **present it to the user for confirmation** (the user may know business facts
   that are not visible in tracking — for example, "our trial doesn't actually require a card" — this kind of information
   cannot be seen in the data)
   ↓
8. Output the "list of divergence points to confirm for this project" per the mapping table → proceed to segment 1.3
```

**Key reminder**: step 7 must be confirmed by the user. Data can only reflect tracking facts, not business facts. For example:

- Tracking cannot show whether "service continues to the end of the period after cancellation" or whether it is "immediate revocation" — that is a business rule
- Tracking cannot show whether "the trial requires a card" — that determines the comparability of conversion rates
- Tracking cannot show whether "spend for a certain channel has stopped" — that determines whether a zero value is normal or an anomaly

**If the identification conclusion is wrong, everything afterwards is wrong.** Better to ask one extra question.
