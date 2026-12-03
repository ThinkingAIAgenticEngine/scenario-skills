# Step 03: Conversion Funnel

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

## Objective

Locate the largest drop-off in the confirmed conversion chain. Measure trial conversion for trial paths and direct paid conversion for no-trial paths.

## Input

- `{{workspace_dir}}/project_profile.json`
- `{{workspace_dir}}/conventions.json`
- `{{workspace_dir}}/project_mapping_resolved.md`

## Output

- `{{workspace_dir}}/conversion_funnel.json`

---

## Execution Steps

### 3.1 Determine the chain

**The shape of the chain is decided by the model identified in Step 01; it is not fixed.** Typical shapes:

| Customer model | Chain |
|---|---|
| No trial | activation → paid → first renewal |
| Free trial | activation → trial → paid → first renewal |
| One-time purchase + subscription upgrade | activation → one-time purchase → subscription → renewal |
| Consumable subscription | activation → trial/paid → quota consumption → renewal |

**Customers with more than one chain (such as trial / no-trial), must run each chain separately**; do not merge them.

### 3.2 Data fetching

Use the confirmed event and conditions for each ordered stage. For split events that uniquely identify a stage, the event itself is the stage criterion. For events shared by multiple stages, apply the verified discriminator for the stage. A snapshot can serve as a stage only when the observed transition proves that stage occurred.

The conversion window is set per the customer's business — trial customers usually need it to cover the full trial period plus the paid decision period.

### 3.3 Compute the three groups of metrics

| § | Metric | Key point |
|---|---|---|
| §7 | Activation → trial conversion | customers without a trial mechanism skip this |
| §8 | Trial → paid conversion | Skip for chains with no trial. Interpret trial paths with their confirmed trial length and observation window. |
| §9 | Subscription conversion funnel | user count at each link + per-link conversion rate + cumulative conversion rate |

For detailed definitions see `subscription_metric_definitions.md` §7-§9.
For a confirmed no-trial path, record §7 and §8 as not applicable and compute §9 from activation through payment and the observable renewal stage. Keep the paid funnel results even when a later stage has no mature cohort, and mark that stage's unavailable results explicitly.

### 3.4 Observation bias

**Bias one: in trial vs trial ended without paying**

For trial paths, recent users may still be within the trial period. Counting them as "trial without payment" understates recent conversion.

Handling: count the "in trial" users separately and label them; or use "users who have completed the trial period" as the denominator.

**Bias two: right censoring**

Newly entered funnel users may not have finished the chain yet. This must be labelled when comparing across cohorts, or restrict the comparison to cohorts whose observation period has already passed.

### 3.5 Comparison by dimension

Run the grouping at least by **channel** and by **country** — differences in conversion rate are often concentrated in particular channels, and this is the main source of subsequent action recommendations.

## Acceptance Criteria

- [ ] Chain shape derived from the Step 01 model, never assumed; one chain per variant when the customer runs several
- [ ] Conversion window set from the customer's business — for trial customers it covers the trial period plus the paid decision period
- [ ] §9 computed for every applicable path. §7 and §8 computed for trial paths and marked not applicable for no-trial paths.
- [ ] For trial paths, "in trial" users distinguished from "trial ended without paying"
- [ ] Right censoring labelled before any cross-cohort comparison
- [ ] Grouped at least by channel and by country
- [ ] `conversion_funnel.json` written to `{{workspace_dir}}`

---

## Status Output

| Status | Condition |
|---|---|
| `STEP_SUCCESS` | Applicable funnel data fetched and verified, including valid no-trial paths |
| `STEP_EMPTY` | The scoped query succeeded and returned no observations for any applicable funnel path. Write an empty result with its scope. |
| `STEP_ERROR` | some dimensions failed (label, continue) |
