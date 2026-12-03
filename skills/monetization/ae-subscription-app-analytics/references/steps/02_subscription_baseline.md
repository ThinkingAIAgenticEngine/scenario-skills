# Step 02: Subscription Scale and Structure

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

## Objective

Compute the subscription scale baseline: new, active, cancelled, state distribution, period structure, cohort curve. This is the source of the base counts for every later analysis, and the first gate for convention consistency.

## Input

- `{{workspace_dir}}/project_profile.json`
- `{{workspace_dir}}/conventions.json`
- `{{workspace_dir}}/project_mapping_resolved.md`

## Output

- `{{workspace_dir}}/subscription_baseline.json`
- `{{workspace_dir}}/consistency_check.json` (the consistency check result)

---

## Execution Steps

### 2.1 Data fetching

Compute subscription state in aggregate SQL using the confirmed conventions. Carry three separate inputs through the aggregation: current C3 category, access evidence, and billing evidence. Use the confirmed subscription identity and one chain definition for deduplication, state reconstruction, and membership counts.

| Convention | Evidence |
|---|---|
| `C1_cancel_semantics` | Track a confirmed cancellation separately from access. Immediate revocation ends access on cancellation. A cancellation that takes effect at period end uses the verified service end or entitlement state. For grace, use its confirmed end or explicit access evidence recorded during grace. With missing grace evidence, leave access unknown. |
| `C2_active_definition` | Apply the chosen definition to the confirmed evidence. `not_cancelled` uses the actual cancellation flag. `not_expired` uses entitlement. `paid_not_refunded` requires evidence of a successful payment and no refund for the same current cycle. Confirm refund absence via an explicit negative flag or complete matching refund history. Apply the C1 service boundary for cancellations or grace. |
| `C2_as_of_basis` | Use today's actual as-of time or the confirmed historical observation point. |
| `C3_state_mapping` | Resolve the current tracked category from verified state values or verified lifecycle roles for split sources. For an intermediate state, use access or end evidence that applies to that state. Carry unresolved access as unknown. A mapped active snapshot alone establishes neither a billing anchor nor actual payment. |
| `C4_trial_counts_as_active` | Apply the trial rule when evidence identifies a trial. An identified trial with missing C4 is unresolved. A confirmed no-trial model can omit C4. |
| `C9_period_source` | Apply the selected expiry rule to an actual lifecycle start or renewal when no authoritative expiry is available. |

The current cancellation flag and active membership can both be true when cancellation takes effect at period end and the chosen active definition is still satisfied. Compute the two memberships independently. Keep an unresolved value separate from a negative membership. Use an exhaustive, mutually exclusive partition only for the category or cut that actually supplies one.

**Lifecycle events and snapshots**

- Distinguish actual subscription starts, trial starts, and successful renewals from snapshots before running the query. For a snapshot, use its verified current values and authoritative end when present. Its observation timestamp does not establish a new lifecycle start or extend an existing period. A trial snapshot without current access evidence needs an actual trial start to derive expiry.
- Accept confirmed access and cancellation flags, service and grace ends, and current-cycle paid/refunded flags. Associate payment and refund events to the matching chain and cycle before evaluating `paid_not_refunded`. When an actual start or renewal establishes a new cycle, reset prior-cycle payment/refund and entitlement evidence. Use the latest verified access observation for the current cycle, including any end on that observation, and keep its effective time distinct from the billing start.
- Derive expiry from the actual billing or trial start with C9 only when a confirmed end or access state is unavailable. Use calendar arithmetic for natural periods. For approved `fixed_days`, use the explicit day counts and explain calendar drift in Chapter 7. Apply trial detection first and keep unknown or unresolvable expiry separate.
- Project verified SQL expressions into `event_time`, `sub_state`, `sku` and `period` aliases when deriving an expiry. Use `python3 scripts/period_resolver.py --mode gen-case --conventions "<workspace_dir>/conventions.json"` to generate the C9 expression.

### 2.1.1 Point-in-time truncation

For `observation_point`, truncate the state and billing evidence to `event_time <= <as_of>` before selecting the latest qualifying rows. Preserve the source's confirmed event order when timestamps tie. Events after the cutoff can otherwise change cancellation, grace, payment, or access evidence for the earlier snapshot. Keep the cohort-entry definition and revenue observation window separate. For `today`, use the actual analysis-time snapshot.

See `anomaly_patterns.md` Pattern 1 for a controlled comparison. Interpret changes by the chosen memberships. For example, a later cancellation should change the cancellation flag, while an until-period-end definition can preserve access inside the paid period.

**Local reference input**: use `python3 scripts/state_machine_reference.py` for a bounded reference comparison. Group the sample by the same confirmed subscription chain, keep the confirmed order for tied times, and normalize `type` to actual `subscribe`, `renew`, `trial`, `payment`, `cancel`, `refund`, `grace`, or `snapshot` roles. Use `state` or `sub_state` for the C3 snapshot value. Optional normalized evidence includes `entitlement_end`, `grace_end`, `entitlement_active`, `cancelled`, `paid`, and `refunded`. Supply timestamps in the same confirmed analysis timezone. Set `C2_refund_history_complete: true` only for verified complete matching refund histories. The reference result exposes separate `active` and `cancelled` booleans or `null` and the tracked C3 category. Compare results only with SQL using the same identity, confirmed input scope, events, definitions, and timestamp order. Use the aggregate SQL results for the report.

### 2.2 Compute the six groups of metrics

| § | Metric | Notes |
|---|---|---|
| §1 | New subscription scale | user-level first subscription, not the first within the window |
| §2 | Active subscription scale | per the C2 convention |
| §3 | Cancellation scale and cancellation rate | the choice of base must be stated |
| §4 | Subscription state distribution | including the `unknown` share |
| §5 | Subscription period structure | count and subscription share by period. Steps 04 and 05 supply period renewal rate and revenue share |
| §6 | Cohort size curve | per the C5 source |

For detailed definitions see `subscription_metric_definitions.md` §1-§6.

Use the atomic field names from the metric definitions. Emit `total` and `active_users` for the same population and observation point. Emit `active_unknown` for unresolved active membership within that population. Emit `intermediate` when that state applies, and `cancelled`, `cohort_users` and `paying_users` for the corresponding confirmed scopes. Keep grouping dimensions separate from the numeric count map supplied to the checker.

Emit `subscription_period_mix` as an array of rows with a `period` of `week`, `month`, `quarter`, `year`, or `unknown`. For each relevant period, provide `subscription_count`, `eligible_subscription_total`, and `subscription_share` (a number from 0 to 1). Use the same confirmed eligible subscription grain, snapshot or window, and canonical period mapping for the period counts and denominator. Count each eligible unit once and include eligible units with unresolved period in `unknown`. Precompute the share here as count divided by the common eligible total. Use zero for observed zero counts on verified complete coverage. An unavailable count or denominator yields `null`; a verified zero eligible total leaves its shares `null`. Record the grain and scope with the period mix so Step 07 can match the Step 04 and Step 05 period rows accurately.

### 2.3 Consistency check (hard gate)

Run `python3 scripts/consistency_check.py` on the count atoms and pass the confirmed `conventions.json`. Use a count map for one population at a time and supply `--scope-id` with a verified identifier for its run, population, and observation scope. For per-group checks, pass the counts and scope identifier for that particular group. Use optional bounds when their numerator has the same population as `total`.

| Check | Required evidence |
|---|---|
| Non-negativity | Every supplied count is non-negative. |
| Active count upper bound | Valid counts for both `active_users` and `total`, with `active_users` ≤ `total`. The checker also accepts `active` from older inputs. |
| Other upper bounds | Validate supplied or explicitly bound `cancelled` and `intermediate` counts. Omit a count when the check is inapplicable. |
| Active membership coverage | When `active_unknown` is supplied or bound, require a valid count and check that `active_users + active_unknown ≤ total` over the same population. |
| Customer identities | Every declared identity must supply all operands. Declare a sum-of-states identity only when the states form an exhaustive, mutually exclusive partition under the confirmed conventions. |

Use `metric_keys` to bind logical names to available count fields only when query aliases differ. Missing or invalid required counts and declared identity operands fail the check. Continue only on a successful process exit and `passed: true`. On a failed check, report the exact discrepancy and transfer to Step 08.

Validate ratio denominators in the step that computes the ratio. A zero or missing denominator leaves the ratio uncomputable.

### 2.4 Output

Write `subscription_baseline.json` and `consistency_check.json` as a pair for the same run and confirmed scope. Store the expected `consistency_input` on each checked baseline scope, including `scope_id`, the exact `counts` supplied to the checker, and the applicable `metric_keys` and `identities`. Preserve each checker result and its `checked_input` in the paired report. A grouped report may wrap the checker results by scope. Before report assembly, Step 07 matches the scope, exact count atoms, and check policy for the baseline it uses. After a diagnostic correction, rerun the applicable query and check and replace the pair together.

## Acceptance Criteria

- [ ] State machine uses confirmed lifecycle, snapshot, entitlement, and billing evidence. Derived expiry uses the CASE from `period_resolver.py`
- [ ] Point-in-time truncation applied when `C2_as_of_basis = observation_point`
- [ ] §1-§6 computed. The period mix contains canonical period counts and shares, including unresolved periods
- [ ] Key names match the atomic-field contract in `subscription_metric_definitions.md`
- [ ] `consistency_check.py` used the confirmed conventions and passed every required count and identity check
- [ ] `subscription_baseline.json` and `consistency_check.json` written to `{{workspace_dir}}`
- [ ] Any consistency failure reported faithfully — no smoothing — and branched to Step 08

---

## Status Output

| Status | Condition |
|---|---|
| `STEP_SUCCESS` | data fetched successfully and the consistency check passed |
| `STEP_EMPTY` | the query succeeded but there is no data (write an empty placeholder, continue) |
| `STEP_ERROR` | some groupings failed (label Data Missing, continue) |
| `STEP_FATAL` | the consistency check failed and the diagnosis cannot be resolved in this step → transfer to Step 08 |
