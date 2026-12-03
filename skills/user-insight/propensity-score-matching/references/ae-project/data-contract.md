# AE Cohort Data Contract

## Required Fields

| Field | Type | Description |
|---|---|---|
| `user_id` | string | Unique user identifier, used only for linkage and output |
| `treatment` | integer | Whether the user received treatment; values must be 0 or 1 |
| `outcome` | numeric, optional | Post-treatment outcome |
| covariates | numeric | Pre-treatment covariates |
| `psm_total_rows` | integer | Full eligible cohort size from AE SQL before export |

Return one row per eligible user from the verified AE project query. Apply the same eligibility criteria to both groups. Use distinct columns for ID, treatment, outcome, and covariates. Keep null fields present.

## Recommended Covariates

- User profile: account age, country or region, platform, acquisition channel, and device tier.
- Pre-treatment activity: login days, session count, and play time.
- Pre-treatment progression: level, stage, power, and resource inventory.
- Pre-treatment monetization: historical revenue, payment count, and recency of last payment.
- Pre-treatment campaign exposure: prior campaign participation and previous messaging.

Encode categorical variables as 0/1 indicators in the AE SQL query. Group rare categories into "other" to reduce sparsity and complete separation.

## Prohibited Fields

- Any behavior or attribute generated after treatment.
- Activity, revenue, or retention information from the outcome window.
- Mediators directly changed by the intervention.
- User IDs, order IDs, device IDs, or other identifiers as covariates.
- Derived fields that directly contain outcome information.

## Timeline

```text
Eligibility ── Covariate window ── index_time/treatment ── Outcome window
```

Use a consistent time zone and identical window boundaries for all users. Record the source-system time zone when computing cross-day retention or revenue metrics.

## Align Eligibility, Assignment, and Follow-up

- At time zero, both groups meet the same eligibility criteria and have the same opportunity to receive the intervention. Measure baseline attributes strictly before that point and follow both groups for the same duration and with the same outcome maturity cutoff.
- For a Push sent at 10:00 on August 1, compare eligible recipients with eligible users who could have received it at that send time. Use the same preceding baseline window and the same next 7 days for each group. Treat message delivery as the exposure if that is the question. Opening the message is measured later and requires a separately defined comparison.
- For staggered starts, define contemporaneous risk sets. State how later treatment, repeated eligibility, and overlapping follow-up are handled. The bundled one-row-per-user matcher fits one comparison at a time and does not enforce time strata. Use independently designed strata when calendar or eligibility matching is required. Stop or redesign when a comparable control index time or defensible follow-up cannot be assigned.
- Use zero for an observed absence under complete follow-up. Keep missing records, incomplete tracking, and immature windows distinguishable. If outcome maturity cannot be established, deliver matching-only diagnostics until the follow-up design is resolved.

## Data Quality Checks

- Verify that total rows equal unique `user_id` values.
- Verify that `treatment` contains only 0 and 1 and that both groups have observations.
- Report baseline missingness by column and treatment arm. The script excludes rows with null or blank covariates and rejects malformed, non-numeric, or non-finite nonblank covariates. It separately tracks missing or invalid outcomes and preserves those users during matching.
- Check why covariates or outcomes are missing, especially when missingness differs by arm. If any matched outcomes are missing or invalid, the script withholds ATT without changing the matched sample.
- Check for near-constant covariates and extreme outliers.
- Freeze the covariate list before modeling to avoid outcome-driven variable selection.

## Recommended Production Gates

| Check | Gate | Action when failed |
|---|---|---|
| Treated users | At least 100 recommended | Label exploratory or extend the observation period |
| Candidate controls | At least 200 recommended | Extend the pool or consider replacement after overlap inspection |
| Duplicate user IDs | Exactly 0 | Stop and correct aggregation |
| Exclusions for blank baseline fields | At most 5% in each arm for a clean pass | Withhold ATT above 5%. Above 10% in either arm, classify matching quality as failed |
| Treatment values | Only 0 and 1 | Stop and correct treatment mapping |
| Window leakage | Exactly 0 post-treatment covariates | Stop and rebuild fields |

The script's ability to run on a small dataset is not evidence that the estimate is operationally reliable.

Alignment reference: [Hernan et al., Specifying a target trial prevents immortal time bias and other self-inflicted injuries in observational analyses](https://pmc.ncbi.nlm.nih.gov/articles/PMC5124536/).
