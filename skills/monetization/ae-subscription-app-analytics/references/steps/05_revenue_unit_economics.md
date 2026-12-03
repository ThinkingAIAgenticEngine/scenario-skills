# Step 05: Revenue and Unit Economics

> **Localization**: the English strings in this document are templates. Render user-facing content into `{{output.language}}` (see SKILL.md → Language Convention).

## Objective

Quantify subscription revenue and compute ARPU, ARPPU, LTV, CAC, ROI, payback, and refund rate from reproducible inputs.

## Input

- `{{workspace_dir}}/project_profile.json`
- `{{workspace_dir}}/conventions.json`
- `{{workspace_dir}}/subscription_baseline.json` (reuse counts when their cohort and dimensions match)

## Output

- `{{workspace_dir}}/unit_economics.json` with the original atomic inputs, ratio results, `period_revenue_mix`, and reasons for missing values

---

## Execution Steps

### 5.1 Retrieve revenue and cost inputs

Use the platform revenue model for supported atomic amounts and counts, including paying users and cumulative revenue by observation day. Verify returned metric titles, cohort dates, and group keys. Request at most four metrics per call. Split larger requests into batches with the same definition and range, then join by verified cohort and group keys.

Fetch any remaining amounts and counts through read-only AE queries with the same population, time zone, filters, and dimensions. This includes refunds, cost amounts, and cases in which currency conversion, subscription-only revenue, revenue share, or cross-period refunds require a separate aggregation. Explain any fallback in Chapter 7.

Platform LTV or ROI may be fetched to cross-check the calculated values if the platform definition matches the confirmed share basis, refunds, population, dates, and cost attribution. Include a cost measure whenever requesting platform ROI.

### 5.2 Apply the confirmed revenue and refund basis

- Use the confirmed C7 currency, share, and refund conventions. For amounts before share, supply a verified share ratio. When a required convention is unconfirmed, retain the original amounts and counts with their known source basis. Leave net revenue, net ARPU and ARPPU, LTV, ROI, and payback `null` and record the reason.
- Collect cumulative revenue and, for `refund_handling=excluded`, cumulative refunds for each required observation window (D0, D1, D3, D7, D30, and each point in an optional daily curve). Use the same cohort, dimensions, currency, share basis, and confirmed refund timing for each revenue/refund pair.
- Use known zero for a covered window with no refunds. Keep unobserved refunds `null` and mark the corresponding net value Data Missing. If `refund_handling=negative`, the supplied revenue amount already includes refunds. Gather separate refund amounts when computing the refund rate.
- If the customer also earns from one-time purchases, consumables, ads, or other sources, collect subscription-only and combined figures as separate inputs and label the results.

### 5.3 Verify the acquisition scope

Select the confirmed acquisition basis and prove that the revenue cohort and acquisition costs belong to the same acquired population. Check the project, identity and entry event, attribution rules, acquisition dates and time zone, grouping, and currency independently on both sides. Record the evidence and assign equal `cohort_scope` and `cost_scope` identifiers when they match.

| `acquisition_basis` | Required count | Revenue population |
|---|---|---|
| `install` | `install_count` | Users acquired via the verified installations |
| `activation` | `activation_count` | Users acquired via the verified activations |
| `paying` | `paying_users` | Paying users in the verified acquisition cohort |

`cohort_users` must equal the selected count and represent the same members. Count equality alone cannot establish membership. Recompute the cohort and its counts in the matched scope when the Step 02 baseline uses a different definition. Keep the same population across windows and the daily curve. Independently verify each curve's scope and supply its matching `ltv_curve_scope`. If a cohort has yet to mature through D30, omit that window or query a consistently mature cohort across the series.

### 5.4 Compute six groups of metrics

| § | Metric | Key points |
|---|---|---|
| §14 | Revenue structure and cumulative revenue | Apply the confirmed refunds and share to each window |
| §15 | ARPU / ARPPU | Use active, cohort, and paying counts for the same revenue scope and label the denominator |
| §16 | LTV | Divide cumulative net revenue by the matching cohort count |
| §17 | CAC and payback period | Combine verified net LTV windows and any matching daily curve |
| §18 | ROI | Divide window net revenue by matched acquisition cost |
| §19 | Refund rate | Use comparable gross amounts or paid and refunded order counts |

### 5.5 Compute report values from atomic fields

Build the input JSON according to the [atomic field contract](../subscription_metric_definitions.md#atomic-field-contract-the-interface-between-scripts-and-data-fetching) and run `python3 scripts/unit_economics.py`. Use `cac_aligned`, `roi_dN`, and `payback_days` for acquisition judgments. CAC uses the verified acquired population and its matched spend, regardless of C7 availability. If alignment fails, keep accessible standalone values and mark the dependent acquisition values Data Missing.

Check payback against every verified same-scope LTV observation from D0, D1, D3, D7, D30 and any matching daily curve. Compare unrounded values for overlapping days. If the curve and a window disagree at the same day, verify the scope and net values before reporting payback. Read the verified observations in day order. Later refunded revenue can reduce cumulative LTV without erasing an earlier observed crossing. A first crossing is exact when the observations cover D0 through that day. If there are earlier gaps, report the first observed recovery day as an upper bound and carry the script's approximation note into the report. Preserve `null` results and reasons from `_notes` and stderr. Include the original atoms and formula inputs in the report appendix.

### 5.6 Persist the revenue mix by billing period

For each report scope, record `period_revenue_mix` rows with `period`, `net_revenue`, `total_net_revenue`, and `revenue_share`. Use the canonical `period` keys `week`, `month`, `quarter`, `year`, and `unknown`. Translate display labels only during rendering.

- Aggregate revenue and refunds by the confirmed billing period of the subscription. Use the matching transaction's period for an attributable refund and apply the confirmed C7 refund timing. Put amounts whose period is unresolved in `unknown`. Count each amount once. Retain the raw grouped `revenue_total` and `refund_amount` inputs and their coverage evidence for the appendix.
- Independently aggregate the denominator for the same project, revenue population, report time window and time zone, currency, and filters without the period grouping. Apply the same C7 conventions to the group totals and the denominator. Reconcile the sum of comparable groups, including `unknown`, against the independently calculated total before rounding for display.
- For verified comparable inputs and a positive reconciled denominator, write each group's `revenue_share` as its `net_revenue` divided by the matching `total_net_revenue`, stored as a proportion. Keep missing group values unknown. Keep shares `null` when scope or coverage cannot be verified, the amounts do not reconcile, or the denominator is missing, zero, or negative. Record the reason and preserve amounts that are independently known.

## Acceptance Criteria

- [ ] Model results match the selected metric titles, cohort, and grouping keys
- [ ] Share and refund basis verified, including matched inputs for each window
- [ ] Any mixed monetization, fallback queries, and incomplete inputs documented
- [ ] Acquisition basis, membership, dates, grouping, cost, and currency verified for ROI and payback
- [ ] The report uses ratios reproducible from the atomic fields
- [ ] Payback uses every verified same-scope window and curve observation, with conflicts and gaps disclosed
- [ ] `period_revenue_mix` records comparable amounts and calculated shares, with unknowns flagged
- [ ] `unit_economics.json` written to `{{workspace_dir}}`

---

## Status Output

| Status | Condition |
|---|---|
| `STEP_SUCCESS` | Retrieved inputs support all applicable report metrics |
| `STEP_EMPTY` | No revenue or acquisition data was available for the requested scope |
| `STEP_ERROR` | Some expected inputs or their alignment could not be verified. Preserve available metric values and mark the affected values Data Missing |
