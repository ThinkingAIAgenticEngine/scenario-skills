# PSM Methodology

## Objective

The propensity score is the probability of receiving treatment conditional on observed pre-treatment features. Matching untreated users with similar scores approximates the counterfactual outcome for treated users. The default estimand is:

```text
ATT = E[Y(1) - Y(0) | T=1]
```

## Default Implementation

- Estimate propensity scores with logistic regression.
- Standardize numeric covariates before fitting.
- Apply L2 regularization to reduce complete-separation risk.
- Fit with limited-memory BFGS and loss backtracking. Check gradient convergence before releasing ATT. Reuse one fit for alternative calipers on the same AE cohort.
- Retain only the overlap of treatment and control propensity-score ranges.
- Perform greedy nearest-neighbor matching on the propensity-score logit. Use stable user-ID ordering for ties. Each matched treated user has the requested number of controls, with weights summing to one for that treated user.
- Default to 1:1 matching without replacement and a caliper equal to 0.2 times the combined in-support logit standard deviation. This is a starting point within this implementation. See [Austin's caliper simulation study](https://pmc.ncbi.nlm.nih.gov/articles/PMC3120982/).
- Evaluate balance with standardized mean differences (SMD). Use the pooled pre-match within-arm population SD for both pre- and post-match calculations. Equal means with zero variance yield zero SMD. Unequal means with zero variance fail the balance check, with the affected variables named in the report.
- Measure treated match rate out of all eligible treated users in the input. Show the complete-case rate separately. Compute effective control sample size from aggregated control weights as squared total weight divided by the sum of squared weights.

## Effect and Uncertainty

- The point estimate averages each matched treated user's outcome minus the mean outcome of that user's controls. Apply it to the matched treated population. Compare the matched population with the original treated population before considering rollout.
- With disjoint control sets and at least two matched treated users, the script reports a normal approximation from the variation of matched-set differences. It is conditional on the chosen matches and does not capture design selection, unmeasured confounding, or clustered dependence. Use a design-appropriate external inference method when these matter.
- When controls are reused, the matched differences share observations. The script reports the point estimate when eligible and leaves the interval unavailable. For a binary outcome, multiply the raw effect by 100 to express percentage points.

## Interpretation Limits

PSM depends on assumptions that cannot be fully verified:

1. **Conditional exchangeability**: all confounders affecting both treatment and outcome are observed and included.
2. **Positivity**: every eligible user type has a nonzero chance of being treated and untreated.
3. **Consistency**: treatment is well defined and comparable across users.
4. **No interference**: one user's treatment does not change another user's outcome.

Describe results as "estimated incremental impact after adjustment for observed characteristics," not as unconditional proof of causality.

## Diagnostic Thresholds

| Metric | Guidance |
|---|---|
| Post-match absolute SMD below 0.10 | Passes the balance check |
| Post-match absolute SMD from 0.10 to below 0.20 | Warning. Report diagnostics and withhold the effect |
| Post-match absolute SMD at least 0.20 or undefined | Fail the balance check and withhold the effect |
| Treated-user match rate below 70% | Fail the coverage check and withhold the effect |
| Propensity scores near 0 or 1 | Poor overlap; consider stopping |

## When Not to Use PSM

- A randomized experiment is feasible at acceptable cost.
- Reliable pre-treatment covariates are unavailable.
- Treatment and outcome timing cannot be established.
- Treatment and control groups have almost no common support.
- The intervention creates strong interference between users or groups.

## Sensitivity Analysis

After freezing the primary specification, optionally report:

- Calipers of 0.1, 0.2, and 0.25.
- 1:1 and 1:2 matching.
- Matching with and without replacement.
- Alternative covariate specifications that were justified in advance.

Show match rate and balance for each specification. Report estimates only for passing designs. Compare treated coverage and control reuse across specifications before attributing a change in ATT to the matching parameter alone.
