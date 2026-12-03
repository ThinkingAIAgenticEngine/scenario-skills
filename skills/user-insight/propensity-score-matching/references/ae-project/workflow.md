# AE Operational Intervention Impact Evaluation

Use verified AE project data exclusively. The production entry point is `scripts/ae-project/run_ae_psm.py`. It executes a read-only AE query and passes the completed AE result directly to the matcher. When AE access, schema, or data is unavailable, report the blocker. Local files, spreadsheets, other platforms, and externally supplied data are outside the input contract.

Run this sequence directly after choosing the AE project path. Use the evidence and thresholds documented here throughout the evaluation.

Use experimental results when credible randomized assignment exists. Use PSM for observational comparisons such as Push delivery and return rate, campaign exposure and revenue, or feature rollout and retention.

## 1. Define the comparison

Establish the intervention, outcome, eligible population, and comparison time. Align eligibility, assignment, and follow-up at time zero. For a Push sent at 10:00, compare recipients with other users eligible at that send time and give both groups equal observation windows. Choose pre-treatment common causes of assignment and outcome. Read [the cohort data contract](data-contract.md) for time alignment, missingness, and staggered starts.

**Output** A design specifying the project, eligibility, treated and control groups, baseline and follow-up windows, and outcome units.

**Stop if** Eligibility, timing, or a key confounder cannot be established. Missing follow-up can allow matching-only analysis. Guild or server assignment requires a method that handles dependence at that level.

## 2. Verify the AE project and shape the query

Follow the project and SQL analysis references in `ae-analysis`. Confirm the host, project, real event and property identifiers, identity, and timezone. Build one bounded read-only SQL query over the verified AE project tables. Apply event date partitions early, aggregate to one row per eligible user in AE, and select only the columns needed for matching. Preserve the full eligible cohort. Follow [the AE adapter](ae-adapter.md) for query shape and lifecycle.

**Output** A reviewed AE SQL definition, verified physical scope, column mappings, and cohort dates.

**Stop if** The project or schema is ambiguous, required data is unavailable, or export is incomplete.

## 3. Fit and match

Use one export and one fitted model for the primary match and predeclared caliper comparisons. Substitute the verified values and query file in this example:

```bash
python3 -B scripts/ae-project/run_ae_psm.py \
  --host "$ae_project_host" --project-id "$ae_project_id" \
  --query-file reviewed-ae-query.sql \
  --covariates level,login_days,pre_pay,vip --outcome-col revenue_7d \
  --output-dir psm-primary --sensitivity-caliper 0.10
```

The defaults are 1:1 nearest neighbor without replacement and a caliper of 0.20 times the combined in-support propensity-logit standard deviation. Omit `--outcome-col` for matching only. Both modes fetch data from AE. Use a new output directory per run.

**Output** `report.json`, `matched_pairs.csv`, and `scored_users.csv`. The two CSVs are result files. The report records the AE request, run and artifact IDs, SQL hash, and separate export and computation timings.

**Stop if** The AE query fails, the cohort is incomplete, IDs are duplicated, or common support or caliper matches are absent. Read [the method](methodology.md) for fitting and uncertainty.

## 4. Apply quality gates

| Check | Decision |
|---|---|
| Invalid treatment, duplicate IDs, timing leakage, or no common support | Correct the query or design |
| Model failed to converge, coverage below 70%, any post-match absolute SMD at least 0.20 or undefined, or baseline exclusions above 10% in either arm | Fail match quality and withhold ATT |
| Any post-match absolute SMD from 0.10 to below 0.20, or baseline exclusions above 5% and up to 10% in either arm | Flag match quality and withhold ATT |
| Any matched outcome missing or invalid | Keep the matches and withhold ATT |
| All automated gates pass | Check the study design before interpreting ATT |

Measure coverage against all eligible treated users, including baseline exclusions. Review arm counts, exclusions, pre/post standardized mean differences (SMD), and unique and effective control counts. Inspect the study design for small samples, dependence, and residual confounding. Read [validation and tuning](validation-and-tuning.md) for sensitivity procedures.

**Output** Diagnostics and any eligible estimate. Use ATT only when the design is defensible, `quality.status=PASS`, and `effect_status=ESTIMATED`.

## 5. Report and verify

Report the AE project, windows and timezone, sample counts, match coverage, balance, and reasons for any withheld estimate. Label the coverage denominator as all eligible treated users and report the complete-case rate separately. Express ATT in outcome units. Multiply a 0/1 outcome difference by 100 for percentage points. Report an approximate interval when supported. If controls are reused, show control effective sample size and leave the bundled interval unavailable.

Limit causal interpretation to the matched treated population under the measured-confounder assumptions. Compare eligible sensitivity estimates alongside their coverage and explain material instability before drawing an operational conclusion. Refer to the AE query evidence to reproduce the result. Perform AE write-back only when separately authorized. Respond in the user's language.
