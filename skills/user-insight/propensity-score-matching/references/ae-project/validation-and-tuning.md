# Validation, Sensitivity, and Correction

## Contents

1. Acceptance checklist
2. Reproducible validation fixture
3. Sensitivity comparison
4. Correction log
5. Decision template

## 1. Acceptance Checklist

Validate the workflow at four levels:

### Package validation

- `SKILL.md` contains English frontmatter with `name`, `description`, and semantic `version`.
- The catalog package includes `SKILL.md`, `meta.yaml`, `i18n.yaml`, and any resources under `scripts/`, `references/`, or `assets/`.
- The Python script compiles without syntax errors.

### Input validation

- Source is a fresh, verified AE SQL export with successful run and artifact IDs. Reject external files, missing or partial exports, and mismatches against `psm_total_rows`.
- One row per unique user.
- Treatment values are exactly 0 and 1.
- Both treatment groups contain users.
- Covariates are numeric and measured before treatment.
- The optional outcome is numeric and measured after treatment.

### Match validation

- Common support contains treated and control users.
- At least 70% of treated users are matched.
- Every post-match absolute covariate SMD is below 0.10 for a clean pass.
- Propensity-score absolute SMD is below 0.10 for a clean pass.

### Reporting validation

- ATT requires a defensible design, `quality.status=PASS`, and `effect_status=ESTIMATED`.
- Include the absolute effect and matched population. Add relative lift and an approximate interval when supported, and explain any unavailable value.
- Standard output files exist and counts reconcile.

For the AE project workflow, use `scripts/ae-project/run_ae_psm.py` with a reviewed AE SQL query. Use the separately documented general matching workflow for local datasets. Continue reading `quality.status` and `effect_status` before accessing the optional `effect` object. The new solver may alter the match set; compare against the same AE cohort and configuration when evaluating a migration.

Run the generated-data regression checks from the Skill directory:

```bash
python3 -B scripts/ae-project/test_psm.py
```

They simulate the AE CLI boundary and exercise a single export and fit across sensitivity calipers, rejection of local input, partial and incomplete exports, remote failure, row-order stability, missing outcomes, baseline attrition, control reuse, and invalid treatment. They do not verify live credentials or warehouse connectivity.

## 2. Reproducible Validation Fixture

Version 3.0.0's engine was replayed internally on an 800-user synthetic game fixture separate from this package. This fixture is for software regression only and is not an accepted input to the Skill. The bundled regression checks generate their own fixtures.

Fixture design:

| Item | Value |
|---|---:|
| Users | 800 |
| Treated users | 258 |
| Candidate controls | 542 |
| Pre-treatment covariates | `level`, `login_days`, `pre_pay`, `vip` |
| Continuous outcome | `revenue_7d` |
| Injected true ATT | 8.0 outcome units |

Primary 1:1 matching result:

| Diagnostic | Result | Gate |
|---|---:|---:|
| Matched treated users | 233 | Informational |
| Treated-user match rate | 90.31% | At least 70% |
| Maximum post-match absolute SMD | 0.0670 | Below 0.10 |
| Estimated ATT | 8.2194 | Compare with injected 8.0 |
| Approximate 95% interval | 7.4946 to 8.9441 | Includes injected effect |
| Relative lift | 45.41% | Context only |

Acceptance interpretation:

- Matching and balance pass the production thresholds.
- Estimated ATT differs from the injected truth by about 0.22 units, within the reported uncertainty.
- This fixture validates implementation behavior only. It does not validate the exchangeability assumption for a real business dataset.

Tested sensitivity outcomes:

| Specification | Match rate | Max post SMD | ATT | Gate result |
|---|---:|---:|---:|---|
| Caliper 0.20, 1:1, no replacement | 90.31% | 0.0670 | 8.2194 | PASS |
| Caliper 0.10, 1:1, no replacement | 89.53% | 0.0678 | 8.1729 | PASS |
| Caliper 0.20, 1:2, no replacement | 69.38% | 0.1208 | Withheld | FAIL |

The 1:2 run returns pairs and diagnostics. Its coverage and balance are below the reporting requirements, so it has no `effect` object.

On the same preprocessed synthetic matrix, median model-fit time decreased from 0.797 s (v2.1.0, three runs) to 0.0063 s (v3.0.0, seven runs). This microbenchmark excludes AE query, export, matching, and report I/O. Inspect `timing_seconds` in a live run to distinguish AE export from local computation.

## 3. Sensitivity Comparison

Freeze the causal question, eligible population, outcome window, and core covariates before running alternatives. Use this table:

| Specification | Caliper | Ratio | Replacement | Match rate | Max post SMD | ATT | 95% interval | Decision |
|---|---:|---:|---|---:|---:|---:|---|---|
| Primary | 0.20 | 1:1 | No | | | | | |
| Tighter | 0.10 | 1:1 | No | | | | | |
| Wider | 0.25 | 1:1 | No | | | | | |
| More controls | 0.20 | 1:2 | No | | | | | |
| Scarce controls | 0.20 | 1:1 | Yes | | | | | |

Treat the result as robust only when reasonable passing specifications preserve the business direction and do not materially alter the magnitude without explanation. Do not use a failed specification to average with a passing one.

If a randomized A/B test is feasible, use it as the preferred future validation. PSM may be used to design eligibility or estimate historical baselines, but it must not replace credible randomization.

## 4. Correction Log

Record every change in order:

| Attempt | Triggering failure | Change | Causal justification | Match rate before/after | Max SMD before/after | Kept or rolled back |
|---|---|---|---|---|---|---|
| 1 | | | | | | |

Correction priority:

1. Fix invalid values, duplicates, missing pages, and time leakage.
2. Correct eligibility and field mappings.
3. Add justified pre-treatment confounders.
4. Add justified nonlinear terms or interactions.
5. Restrict common support or adjust caliper.
6. Allow replacement only for documented control scarcity.

Rollback a change when it does not resolve the targeted quality failure, introduces a higher-priority failure, or was selected based on the observed effect rather than design quality.

## 5. Decision Template

```text
Question:
Population, assignment, and shared time zero:
Source and extraction evidence:
Eligible and complete-baseline users by arm:
Common-support and matched users:
Match rate out of eligible treated users:
Unique controls, maximum reuse, and effective control sample size:
Maximum pre/post-match absolute SMD:
Quality status, effect status, and any withholding reason:
ATT for matched treated users and outcome units, when available:
Relative lift:
Approximate 95% confidence interval:
Sensitivity result:
Residual risks:
Scoped recommendation:
Next validation action:
```
