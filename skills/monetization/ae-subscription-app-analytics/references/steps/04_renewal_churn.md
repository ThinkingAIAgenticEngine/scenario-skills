# Step 04: Renewal and Churn

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

## Objective

Quantify the law of renewal decay, locate the time points where churn concentrates, and forecast the long-term survival of subscription users.

## Input

- `{{workspace_dir}}/project_profile.json`
- `{{workspace_dir}}/conventions.json`
- `{{workspace_dir}}/project_mapping_resolved.md`

## Output

- `{{workspace_dir}}/renewal_churn.json`
  - `renewal_by_ordinal`: rows for the reported series with `period`, `cohort_scope`, `ordinal`, `eligible_users`, `renewed_users`, and `renewal_rate`.
  - `first_renewal_by_period`: rows with the same stable `period` key as the Step 02 period mix and fields `eligible_users`, `renewed_users`, and `renewal_rate` for ordinal 1. Preserve `null` and a reason for unknown scopes or rates.
  - `knee`: the detector result for the reported renewal curve. Preserve `detected` and the knee details or reason. Keep separate results and scopes when reporting multiple curves.

---

## Execution Steps

### 4.1 Renewal ordinal normalization

Use the confirmed event and state mapping to identify the first qualifying subscription and actual renewals, and deduplicate events using a verified transaction or event key when available. Retry, cancellation, and other non-renewal events leave the renewal count unchanged. Trial-to-paid conversion belongs to the first subscription when that matches the confirmed mapping.

Resolve each source ID against `C8_renewal_sources` and the verified event, cohort path, chain and deduplication evidence in the resolved mapping. The legacy scalar `C8_renewal_ordinal_includes_first` applies when the source map is absent and the same choice has been verified for every applicable source. Leave an unconfirmed source's ordinal metrics Data Missing.

For a verified ordinal, subtract one from actual renewal ordinals when that source includes the initial subscription. When `ordinal_field` is `null`, rank deduplicated actual renewal events by their timestamps and a stable tie-breaker over the complete observed history of the confirmed subscription chain. Use separate chains where the confirmed model distinguishes plans or contracts. If either method cannot establish ordinals, mark affected results unknown. Use `renewal_ordinal.py` to check the canonical event sequence on bounded synthetic inputs for each source. Use the confirmed boolean for sources with stored ordinals and `false` for the synthetic check of a chronologically ranked source.

### 4.2 Data fetching

Compute Nth renewal counts by ordinal in aggregate SQL using the confirmed mapping and rules in 4.1. Return distinct users by ordinal, cohort, and period type. Apply the report range to cohort entry. For each ordinal, count eligible cohort members whose observation covers that renewal opportunity under the confirmed billing calendar, as-of date, and source coverage. Count actual renewers from that same eligible population. An unsuccessful renewal does not remove an otherwise eligible user from the denominator when measuring retention from the original cohort.

Pool results only across compatible scopes using matched numerator and denominator counts. If sources can overlap, deduplicate the eligible and renewed members before combining. When membership or maturity cannot be established, leave the affected combined rate unknown. For each period, report the first-renewal rate as ordinal-1 renewed users divided by eligible users of that period. A covered eligible group with zero renewers has rate 0. A zero or unverified eligible count makes the rate unavailable.

Use the retention model for elapsed-time comparisons when the user asks for them. Use the subscription event and start-state filters for the initial event. Use the confirmed renewal event for the return event. If subscriptions and renewals share an event, filter the return event to confirmed renewal states. Calendar-day retention answers an elapsed-time question. Churn timing and subscription lifetime use the confirmed cessation/expiry rules and aggregate subscription histories up to the as-of date.

### 4.3 Compute the four groups of metrics

| § | Metric | Key point |
|---|---|---|
| §10 | Nth renewal retention | the ordinal has been normalized |
| §11 | Renewal decay curve and knee point | Use `python3 scripts/curve_knee.py` on a comparable series. Preserve an undetected result and reason. |
| §12 | Churn timing distribution | bucketed by time since last payment / by which period |
| §13 | Subscription lifecycle length | **mind right censoring**; recent cohorts must be labelled |

For detailed definitions see `subscription_metric_definitions.md` §10-§13.

### 4.4 Look at each period type separately

Show rates separately by period type. For the decay curve, compare ordinals from a consistent cohort scope with sufficient observation for the displayed range. A change in which cohorts are eligible can move successive rates even when renewal behavior is unchanged. Report a knee only when the detector identifies one on a comparable series.

### 4.5 Industry-specific supplementary analysis

Add the corresponding analysis per `{{project.industry}}` (see section 3 of `methodology.md`):

| Industry | Supplementary analysis |
|---|---|
| Utility apps | the relationship between core-feature usage frequency and the renewal rate |
| Content apps | the relationship between content consumption and the renewal rate |
| Health apps | the relationship between consecutive usage days and the renewal rate |
| Education apps | the relationship between progress completion rate and the renewal rate |

If the customer belongs to an industry outside the table, use the general framework and **do not force the driving hypothesis of some industry onto it**.

## Acceptance Criteria

- [ ] Actual renewal events normalized per verified source and checked with `renewal_ordinal.py` on a synthetic history
- [ ] Cross-cohort rates use summed numerators and eligible denominators at the same ordinal
- [ ] `first_renewal_by_period` uses ordinal-1 eligible and renewed counts and retains unknowns
- [ ] Churn uses the confirmed cessation/expiry rules
- [ ] Retention calls filter initial subscriptions and actual return-side renewals according to the confirmed mapping
- [ ] §10–§13 reported where supported, including the detector's result or reason for a missing knee
- [ ] Renewal curves split by period type at least once
- [ ] Industry supplementary analysis added per `methodology.md` §3, or the general framework used without forcing an unrelated industry's hypothesis
- [ ] Right censoring labelled on recent cohorts
- [ ] `renewal_churn.json` written to `{{workspace_dir}}`

---

## Status Output

| Status | Condition |
|---|---|
| `STEP_SUCCESS` | Verified renewal and churn results for the applicable scope, including measured zero renewals in an eligible cohort |
| `STEP_EMPTY` | No eligible cohort or no observations for the scoped analysis. Record the reason and preserve unavailable rates as unknown. |
| `STEP_ERROR` | some ordinals/periods failed (label, continue) |
