# Step 01: Discovery and Convention Confirmation

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> ## ⛔ Mandatory Gate — Must Read Before Starting
>
> **Keep the proposed profile, conventions, and mapping in memory until the summary confirmation in 1.6.** The confirmed files belong in the private run directory.
> **Step 01 unconfirmed → Steps 02-07 must not be entered.**
> **1.5 feasibility self-check failed → `STEP_FATAL`, transfer to the Step 08 diagnosis branch; analysis while carrying a defect is forbidden.**
>
> ### Confirmation Method
> Everything is confirmed through **text with numbered replies**: you list numbered options, the user enters a number.
> Fabricating user replies is forbidden. Skipping confirmation nodes is forbidden. Options must be **bilingual**: `[N] English name — localized meaning`.

## Objective

Accomplish three things, producing the project profile and convention baseline that every later step depends on:

1. **Identify the customer's subscription model** (subscription form / trial mechanism / tiering and periods / event structure / state model)
2. **Detect and map tracking** (standard concept → the customer's actual event names / property names / enum values)
3. **Confirm convention divergence points one by one** (decide dynamically by model which ones to ask, not all ten every time)

## Input

- [../config/project_mapping.md](../config/project_mapping.md)
- [../config/concept_candidates.md](../config/concept_candidates.md)
- [../subscription_models.md](../subscription_models.md)
- [../subscription_conventions.md](../subscription_conventions.md)

## Output

Write into this project's private run directory `{{workspace_dir}}/` (**after 1.6 confirmation**):

- `project_profile.json` — the subscription model profile (including the evidence for the identification)
- `conventions.json` — the convention confirmation result (including the list of degraded items)
- `project_mapping_resolved.md` — the confirmed mapping for this run

---

## 1.1 Base Configuration Validation

Confirm these base items first; if any one is missing you must ask the user, **guessing is not allowed**:

| Item | Validation |
|---|---|
| `project_id` | must be numeric and verified against the active project before reading its data; if the user did not give it, ask |
| Analysis time zone | confirm the UTC offset; when it conflicts with the customer's report, the customer's convention wins |
| Analysis window | `{{window.start}}` ~ `{{window.end}}`; ≤ 180 days is recommended, warn about data volume risk when exceeded |
| State as-of basis | `{{window.as_of}}`, defaults to today |
| Platform | iOS / Android / Both |
| Currency | with multiple currencies, confirm whether unified conversion is needed |

```
[1] Confirm — confirm the configuration above
[2] Adjust — adjust
[3] Terminate — terminate
```

## 1.2 Identify the Subscription Model

### 1.2.0 Prerequisite check: is this a recurring subscription business?

**First confirm the project is within scope, then identify the model.** See step 0 of `subscription_models.md`.

**Necessary characteristics (at least two of the three)**:

- has a **period concept** (the product identifier contains a period keyword / there is a standalone period field / a fixed subscription duration)
- has **subscription state events** (at least two of subscribe / renew / cancel)
- **recurring billing** (the same user's payment amounts show a repeating fixed value)

**Determination method (in order)**: look for period information in subscription event properties → look at the payment amount distribution → look for renewal/cancellation events.

```
[1] Yes — it is a recurring subscription business, continue identifying the model
[2] No — it is not (content purchase / consumable top-up / one-time purchase) → STEP_FATAL, exit this skill
[3] Unsure — not sure, list the evidence observed and let the user confirm
```

When `[2]` is chosen: explain the basis for the judgment (what was observed) and suggest switching to `ae-analysis` for general analysis.
**Do not force the subscription framework onto it.**

> ⚠️ **In Chinese-language contexts "subscription" is extremely easy to confuse.** A reading app's "subscription" often means "subscribing to this book's updates",
> which is a content purchase, not a recurring payment. The basis for the judgment is **whether there is a period and recurring billing**,
> **not whether the event name contains `subscribe`**.

### 1.2.1 Identify the five dimensions (after confirming it is a recurring subscription business)

Identify according to the five dimensions of `subscription_models.md`. **Every step must be based on actual data, not guessing.**

### Execution Order

1. **Pull the list of subscription-related events** — search events with the keywords in section 1 of `concept_candidates.md`
2. **Determine the event structure** (dimension 4) from verified event definitions and properties. Identify how each source distinguishes lifecycle actions or records current states.
3. **Verify scoped aggregate evidence** for the state model (dimension 5). Group by exact discriminator or state value for property-driven sources, or by verified event name for split sources. Map each value or event to its confirmed role. Determine the business state model from the mapped states and entitlement rules rather than the number of raw events or spelling variants.
4. **Use available product and period evidence** to determine tiering and period (dimension 3). Check observed values of the relevant product or period fields, or confirm the business rule when these fields are absent.
5. **Detect trial evidence** (dimension 2) using the applicable event, property or SKU markers. Confirm with the customer whether the project has a trial.
6. **Pull the full list of payment events** → determine the subscription form (dimension 1)
7. **Assemble the model profile card and present it to the user for confirmation**

### Confirmation Protocol

When presenting the identification conclusion you **must present the evidence at the same time**, so the user can check how the conclusion was reached:

```
## Subscription Model Identification Result

| Dimension | Identification conclusion | Basis |
|---|---|---|
| Subscription form | Pure subscription | payment events are all subscription-type, no other in-app purchases |
| Trial mechanism | Free trial (card binding required) | the product identifier contains a trial suffix; the state enum contains a trial value |
| Tiering and periods | Single tier, multiple periods | the product identifier has 3 periods, no tier distinction |
| Event structure | Split events without a state field | confirmed start, renewal, and cancellation events, with counts for each |
| State model | Two-state entitlement | verified service expiry and confirmed access rules distinguish active and inactive |

[1] Confirm — confirm
[2] Adjust — adjust (point out which item is wrong)
[3] Manual — specify the model by hand
```

> ⚠️ **The user must confirm it; it must not be adopted automatically.** Data can only reflect tracking facts, not business facts —
> information such as "does the trial require card binding" and "does the service continue to the end of the period after cancellation" cannot be seen in the data; only the user knows it.
> **If the identification conclusion is wrong, everything downstream is wrong.**

## 1.3 Tracking Detection and Concept Mapping

Execute according to the detection strategy in section 5 of `concept_candidates.md`.

### Matching and Scoring

For each standard concept, score by match strength: exact name match 100% / name contains 80% / description contains 70% / partial match 60%. Take the Top-5.

### Confirmation Protocol (routed by scenario)

| Scenario | Handling |
|---|---|
| **Exact-match group** (a 100% hit exists) | batch confirmation: list all exact hits at once, confirm or adjust them as a whole |
| **Fuzzy-match group** (highest score < 100%) | one by one: list candidates + match score + description, the user picks by number |
| **Core concept with zero candidates** | **offer only "manual input", never "skip"** |
| **Non-core concept with zero candidates** | offer both "manual input" and "explicit skip" |

### Verify lifecycle and state evidence

Use the confirmed project, event set, time window, time zone, and filters for each aggregate.

| Event structure | Evidence and confirmation |
|---|---|
| Single event with a discriminator | Resolve the exact field. Group stored values, including nulls, with counts. Use a stored-value lookup to suggest candidates and the complete aggregate to verify coverage, spelling variants, and unrecognized values. |
| Split lifecycle events | Group counts by verified event name. Confirm which event represents each applicable action, and validate any filter needed to identify that action. Record a state property as inapplicable when event names supply the roles. |
| State snapshot | Group observed state values, including nulls. Confirm current-state and access semantics, and establish the source of entitlement timing. A snapshot describes the state at its effective time. Verify actual starts, payments, renewals, and refunds with separate event or transition evidence when those metrics are requested. |
| Hybrid | Apply the appropriate rule to each source. Verify when records from different sources describe the same subscription action and how to deduplicate them. |

Reconcile grouped counts to the total for each source. Record what was observed and which roles, states or measures remain unresolved. Do not infer user histories from aggregate evidence. Resolve gaps that affect the baseline in the feasibility check. Mark metrics with unavailable evidence as Data Missing without inventing a required role or field.

### Property Source Confirmation

The same concept may have both a user property and an event property, and **their values differ**:

- user property = the user's **current** value
- event property = the value **at the moment the event occurred**

For cohort and attribution analysis, prefer the **event property** — using the user property back-propagates the user's later state onto history and causes bias.

```
This concept has both a user property and an event property; which one should be used?
[1] Event property — the value at the moment the event occurred (recommended)
[2] User property — reflects the current value; historical analysis will have back-propagation bias
```

### Cohort Source Detection

1. First check the project's **user tag list**
2. If a date-type tag is hit (such as "first launch time") → prefer it
3. No tag → fall back to the event stream `MIN`, and **the bias risk must be disclosed**

```
cohort date source:
[1] User tag — user tag (recommended, consistent with the platform convention)
[2] Event MIN — the minimum value of the event stream (will differ from the platform tag, measured up to 20%, must be labelled in the report)
```

## 1.4 Confirm Convention Divergence Points One by One

**First use the model result of 1.2 to decide which divergence points this project needs to confirm** (see the mapping table in `subscription_models.md`), then confirm them one by one.

**C1 / C2 / C5 / C9 are baseline items.** Decide the remaining items from the model and requested metrics. Confirm C7 whenever the report includes net monetary metrics, even for a pure subscription. Confirm C8 for each renewal source that will be analyzed.

### Confirmation Format

For each divergence point, present: **the common practice + its impact on the analysis**, and the user picks by number. Taking C1 as the example:

```
C1 The semantics of "cancellation" — after the user taps cancel, how long can they keep using the service?

[1] Immediate — takes effect immediately (cancelling means losing the service at once)
[2] Until period end — expires without renewal (the service continues to the end of the current period; the App Store / Google Play default)
[3] Grace period — grace period (there is a retry window after cancellation during which the service is still usable)

⚠️ Impact: with [2], cancellations and active subscriptions coexist (cancelled but still within the service period),
   and the two numbers must not be subtracted. With [1] they are mutually exclusive.
```

For C1 and C2, confirm the lifecycle actions and current-state evidence separately. Where available, use a verified entitlement end or access flag. Confirm a grace-period end or access flag for the grace-period choice. For paid and not refunded, require successful payment and refund evidence for the same subscription cycle. A generic subscription event or an active snapshot alone cannot establish payment.

For C4, confirm trial treatment only when the project has trials. For a confirmed no-trial project, record `trial_model: none` in the profile and leave C4 inapplicable. For C7, verify the share basis, refund linkage and timing, and currency for each monetary scope. For C8, confirm each source's ordinal convention and keys using the evidence requirements in [C8](../subscription_conventions.md#c8-renewal-ordinal-start-point).

### When It Cannot Be Confirmed from Data or the Customer

**Prefer having the user specify directly rather than degrading.**

In the field, an FDE often **knows the business rule even though it cannot be seen in the data** — for example the business side says "we only have monthly subscriptions"
but the product identifier contains no period keyword. In this "the answer is known but the tracking does not show it" situation, **specifying is far more accurate than degrading**.

```
When it cannot be confirmed:
[1] Specify — I will specify directly (list the available options for this item and let you choose)
[2] Common practice — handle it by common practice (recorded in the convention description chapter of the report)
[3] Skip — skip the analyses that depend on this item
[4] Terminate — terminate
```

- choosing `[1]`: list the common practices for that item and their respective impacts, let the user pick one, and record it as **user-specified**
- choosing `[2]`: record it into `degraded_items`; it appears verbatim in chapter 7 of the report

An unavailable C7 basis leaves dependent net metrics Data Missing. A source without a verified ordinal may use confirmed, deduplicated renewal chronology. When neither is available, leave that source's ordinal results and affected comparisons Data Missing. A general convention cannot supply missing payment, refund, or renewal evidence.

> **The difference between "user-specified" and "degraded"**:
> - **specified** — there is a clear basis (the business side knows the rule) → written into `conventions.json`, and it **does not count as degraded**
> - **degraded** — no basis, handled with a generic default → recorded into `degraded_items` and **must be declared in the report**
>
> **Never degrade silently.** The customer will certainly reconcile the numbers against their own backend after receiving the report; proactively disclosing the convention's boundaries is the foundation of trust.

### The Special Path for C9: the business side specifies the period

**C9 is the divergence point where the "specify" path is used most often**, so it is explained separately.

When the period cannot be seen in the data (no keyword, no standalone field) but the business side knows the rule:

```
How should the C9 period be resolved?
[1] SKU keyword — the product identifier contains a period keyword
[2] Explicit field — there is a standalone period field among the event properties
[3] Business rule — not visible in the data, but the business rule is clear (you specify it) ← take this one
[4] Fixed days — infer the period unit from the SKU and apply the confirmed fixed day count for that unit (may drift at month ends)
```

After choosing `[3]`, collect the period rules:

```
Please give the period rules (globally uniform or specified per product):

Format: <product identifier or *> → week | month | quarter | year
        the trial period is given separately as a number of days

Examples:
  * → month                          everything is a monthly subscription
  com.app.premium.yearly → year      this product is yearly, the rest are monthly
  trial period: 3 days
```

**The user must be reminded**:

> ⚠️ Please specify a **natural period** (week / month / quarter / year), **not a fixed number of days**.
> A "natural month" is correct at month-end (`01-31 + 1 month = 02-28`); "fixed 30 days" drifts (`01-31 + 30 days = 03-02`).

Record the input needed for the selected approach:

| Source | Inputs to confirm |
|---|---|
| SKU keyword | `C9_period_keyword_map` if SKU keywords differ from the standard natural-period tokens. Confirm keyword priority when multiple tokens can match. |
| Explicit field | The dedicated period field and its stored values. Use `C9_period_field_map` to map non-canonical values to natural period units. |
| Business rule | `C9_period_map`, with exact SKU rules and an optional `*` default. |
| Fixed days | The SKU keyword rules and `C9_fixed_days`, mapping each relevant natural period unit to a positive number of days. Confirm the month-end drift with the user. |

When trials exist, confirm the status values or SKU keywords that identify a trial (`C9_trial_values` or `C9_trial_sku_keywords`) and the positive `C9_trial_days` duration. A separate trial event or flag can be normalized to a confirmed trial status. When there is no trial, leave the marker arrays empty. Persist these conventions only after 1.6 confirmation.

## 1.5 Feasibility Self-Check (small sample)

**Before the real data fetch, first verify with a small sample that the chosen convention runs end to end.** This step intercepts a large amount of rework where "the convention turns out to be unresolvable only after the whole suite has been run".

### Sampling Method

Use a known populated channel and day, or another small scoped sample when that dimension is unavailable. Run the state calculation against the applicable source mapping. For snapshots, verify the effective date and access evidence. For split sources, verify action counts without requiring a state property.
For the trial run, pass the proposed convention JSON to the period resolver over stdin so the feasibility check can generate the same SQL fragment as Step 02 without persisting the proposed configuration.

### Verify Four Things

| Check | Passing criterion | Meaning of failure |
|---|---|---|
| **Parsability** | key state inputs and outputs can be reconciled for a sample with observations | the field mapping or period/access resolution has a problem |
| **State coverage** | `unknown` share < 5% | detection is incomplete, go back to 1.3 to fill the gaps |
| **Distribution plausibility** | each state's share matches business common sense (e.g. active subscriptions should not be 0) | the convention was misunderstood |
| **Convention consistency** | if the customer's convention contains an identity (e.g. `total = active + intermediate + cancelled`), it must hold and be non-negative | the convention definition or the state mapping is wrong |

> ⚠️ **An identity is not a general requirement of this skill.** Verify it only when "an identity genuinely exists in the customer's convention".
> Customers without an identity skip this item.

### Result Handling

```
[1] Pass — self-check passed, proceed to the 1.6 summary confirmation
[2] Retry — go back to 1.3 / 1.4, adjust the mapping or the convention, then retry
[3] Diagnose — transfer to the Step 08 diagnosis branch (cannot be solved in this step)
```

**Self-check failed and cannot be solved in this step → `STEP_FATAL`, transfer to Step 08. Entering 02-07 while carrying a defect is forbidden.**

## 1.6 Summary Confirmation and Persistence

Present the complete summary:

```
## Step 01 Summary

### Subscription model
<the identification conclusions for the five dimensions>

### Tracking mapping
<the final mapping of events / properties / enums>

### Convention confirmation
| Divergence point | Customer choice | Degraded |
|---|---|---|
| C1 cancellation semantics | expires without renewal | no |
| C2 active definition | not expired / basis = today | no |
| ... | ... | ... |

### Degraded items (to be written into chapter 7 of the report)
- <list degraded_items; write "none" if there are none>

### Feasibility self-check
<the results of the four checks>
```

```
[1] Confirm & Continue — confirm and continue (write the files)
[2] Re-adjust — go back and adjust
[3] Terminate — terminate
```

After the user chooses `[1]`:

1. Write `project_profile.json`, `conventions.json` and `project_mapping_resolved.md` into this project's private `{{workspace_dir}}` as defined in SKILL.md.
2. Use that confirmed mapping for the remaining steps of the current run. Treat the package files as read-only.
3. Proceed to Step 02.

## Acceptance Criteria

- [ ] The project is confirmed to be a **recurring subscription** business (1.2.0), with the evidence stated
- [ ] `project_id` validated against the live project — not assumed from the prompt
- [ ] Subscription model identified from actual data and **confirmed by the user** — never adopted automatically
- [ ] Each applicable concept has a verified source or a declared evidence gap. Concepts that do not apply are identified.
- [ ] Lifecycle and state evidence verified with scoped aggregates appropriate to each source, including action counts for split events without a state field
- [ ] C1 / C2 / C5 / C9 and metric-specific choices are recorded in `conventions.json`. Net monetary metrics have C7 evidence, and renewal sources have applicable C8 evidence.
- [ ] `user-specified` items and `degraded_items` are kept apart; only the latter appear in `degraded_items`
- [ ] The 1.5 feasibility self-check passed on a bounded sample, with the `unknown` share < 5%
- [ ] `project_profile.json`, `conventions.json` and `project_mapping_resolved.md` written **only after** the 1.6 confirmation
- [ ] Runtime mappings are isolated to the current project's run directory

---

## Status Output

| Status | Condition | Follow-up |
|---|---|---|
| `STEP_SUCCESS` | all confirmations passed, self-check passed | proceed to Steps 02-04 |
| `STEP_ERROR` | degraded items exist but the user chose to continue | continue, degraded items recorded in chapter 7 of the report |
| `STEP_FATAL` | project unreachable / a core concept cannot be resolved / self-check failed and cannot be solved / the user terminated | transfer to Step 08 or terminate |
