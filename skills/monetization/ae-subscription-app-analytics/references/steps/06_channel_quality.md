# Step 06: Channel Quality

> **Localization**: the English strings in this document are templates. Render user-facing content into `{{output.language}}` (see SKILL.md → Language Convention).

## Objective

Compare channel quality for budget allocation and use self-reported and attributed values to detect coverage gaps.

## Input

- `{{workspace_dir}}/project_profile.json`
- `{{workspace_dir}}/conventions.json`
- `{{workspace_dir}}/subscription_baseline.json`
- `{{workspace_dir}}/unit_economics.json`

## Output

- `{{workspace_dir}}/channel_quality.json` with observed values, source coverage, and reasons for unavailable metrics

---

## Execution Steps

### 6.1 Retrieve data for each channel

Reuse supported revenue-model inputs grouped by channel, country, and campaign. Request at most four metrics per call. Retrieve separate source amounts and counts as needed for cost, refunds, attribution, and conversion. Use the same grouping and cohort rules for each comparison.

### 6.2 Compute the channel quality matrix

Show conversion, renewal, LTV, acquisition cost, ROI, and payback as defined in [§20](../subscription_metric_definitions.md#20-channel-quality-comparison). Apply the Step 05 atomic field contract per channel and verify the acquisition alignment for that grouping. Use a verified channel or campaign scope for the corresponding ROI and costs. Preserve the exact day, observed upper bound, or missing reason for each channel's payback result.

### 6.3 Retain one-sided rows

Fully join the product-side and promotion-side aggregates on their confirmed dimensions so that cost-only and user-only rows stay visible. Coalesce the dimension keys from the two sides to preserve those rows' labels. Normalize channel, country, and campaign keys on both sides with the same verified mapping. If a key remains unresolved, retain the source row and mark it unmatched rather than combining unrelated records under a default key. Compare matched and unmatched groups before ranking.

### 6.4 Preserve unavailable values

Record coverage independently for the product, cost, ad-network, and attribution sources by channel and period. Keep missing or unmatched measures `null`. Use a measured zero, or infer zero from no matching rows only after confirming complete source coverage for that channel, period, and measure.

The coverage record determines what appears in the report.

| Evidence | Output |
|---|---|
| Revenue is present and the cost feed was unavailable | Show revenue. Mark cost, CAC, ROI, and payback Data Missing |
| Cost is present and product tracking coverage is unknown | Show cost. Mark product metrics and dependent ratios Data Missing |
| Cost is present and complete, matched product records show zero revenue | Show revenue `0`. With positive cost and aligned cohorts, ROI is `0` |

Keep unknown results in derived columns if a required operand is missing. Ratios with a zero denominator are unavailable. Configure display filters to retain rows with unknown values when the comparison needs to expose gaps. Rank only rows with complete inputs for the relevant judgment.

### 6.5 Compare self-reported and attributed values

| Field | Meaning |
|---|---|
| Channel self-reported value | Reported by the ad platform, such as `network_installs` |
| Attributed value | Passed back by the attribution platform, such as `installs` |

Output both fields side by side with their coverage. A missing expected row or a sustained change in the two series warrants a coverage check. Confirm interruptions against source-side evidence and record the affected channel, source, and period (see `anomaly_patterns.md` Pattern 6).

## Acceptance Criteria

- [ ] Grouped inputs use the same verified period, cohort, and dimension definitions
- [ ] The full join retains one-sided rows and unresolved source keys are flagged
- [ ] Missing measures and any ratios that depend on them remain `null`
- [ ] Numeric zero is supported by source coverage and the observed measure
- [ ] Reported CAC, ROI, and payback satisfy the Step 05 scope checks per channel
- [ ] Self-reported and attributed fields are both present with coverage status
- [ ] `channel_quality.json` written to `{{workspace_dir}}`

---

## Status Output

| Status | Condition |
|---|---|
| `STEP_SUCCESS` | Retrieval succeeded and the requested channel values have verified coverage |
| `STEP_EMPTY` | Covered sources returned no channel data for the requested scope |
| `STEP_ERROR` | One or more sources, dimensions, or acquisition inputs are unavailable. Preserve available values and flag the affected rows |
| `STEP_FATAL` | Channel dimensions cannot be resolved for comparison. Continue with Step 08 diagnosis |
