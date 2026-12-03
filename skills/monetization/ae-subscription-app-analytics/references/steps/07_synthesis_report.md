# Step 07: Synthesis Report

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> ## 🛑 Template lock
>
> **The report may only be generated following the structure of `templates/report_template.md`; do not invent sections freely.**
> **You are a data filler, not a writer.**
> **100% placeholder replacement; fill missing items with `—`; leaving any placeholder behind is forbidden.**
> **Placeholders use single braces** (`{value}`, `{%}`, `{note}`) — the final check must search by single brace, not by `{{` (see 7.4).
> **Fill block by block, advancing serially, never in parallel** — rationale in 7.2.

## Objective

Load the outputs of Steps 02-06 into the template and mechanically assemble `final_report.md` aimed at the customer's business stakeholders.

## Input

- `{{workspace_dir}}/subscription_baseline.json`
- `{{workspace_dir}}/consistency_check.json`
- `{{workspace_dir}}/conversion_funnel.json`
- `{{workspace_dir}}/renewal_churn.json`
- `{{workspace_dir}}/unit_economics.json`
- `{{workspace_dir}}/channel_quality.json`
- `{{workspace_dir}}/conventions.json` (for the Chapter 7 conventions description)
- `{{workspace_dir}}/project_mapping_resolved.md` (for confirmed report thresholds)
- [../templates/report_template.md](../templates/report_template.md)

## Output

- `{{workspace_dir}}/final_report.md`

---

## Execution Steps

### 7.1 Pre-checks

| Check | Condition | When not met |
|---|---|---|
| Number of successful modules | **≥4 steps** among Steps 02-06 are `STEP_SUCCESS` | `STEP_FATAL`, the report cannot be assembled |
| Baseline consistency | Step 02 is `STEP_SUCCESS` and `consistency_check.json` records `passed: true` for the current run, confirmed scope, and exact baseline counts used in this report | `STEP_FATAL`. Complete diagnosis and rerun Step 02 with the corrected inputs and verified conventions. |
| Convention file | `conventions.json` exists and is complete | `STEP_FATAL` |

Once every pre-check passes, record any remaining missing non-baseline module in Chapter 8. For each checked population in the current baseline, match the checker's `checked_input` against the baseline's `consistency_input`, including the scope ID, exact counts, metric keys, and identities. A missing or mismatched record requires a Step 02 rerun. A diagnosis report describes the correction and its evidence.

### 7.2 Block-by-block filling

**Fill one block at a time, advancing serially in the order below.** Blocks are never filled in parallel — the executive summary in Chapter 1 must synthesize the data from all the later blocks, and only serial progress keeps the conventions consistent across chapters and keeps conclusions from contradicting one another.

| Order | Chapters covered | Input |
|---|---|---|
| 1 | Ch.7 Conventions and Data Boundaries + Ch.8 Appendix | conventions + the status of each step |
| 2 | Ch.2 Subscription Scale and Structure | baseline, plus the per-period results from Steps 04 and 05 |
| 3 | Ch.3 Conversion Funnel + Ch.4 Renewal and Churn | funnel + renewal |
| 4 | Ch.5 Revenue and Unit Economics + Ch.6 Channel Quality | unit_economics + channel |
| 5 | Ch.1 Executive Summary (**written last**) | the content already filled into the previous four blocks |

**Why this order**: the conventions description and the appendix are pure mapping, so locking them down first leaves no rework; the executive summary goes last because it must synthesize all the data — writing it first would miss the revenue- and channel-side findings that are not filled in yet, and those two are exactly where new conclusions are most likely to emerge.

**Filling discipline (applies throughout)**:

- You are a **data filler**, not a writer
- Only numbers present in the input files may be used; **no deriving, no estimating, no fabricating**
- Fill missing data with `—`; **do not substitute 0** (a 0 is read as "genuinely zero")
- Do not change the template's chapter structure or section headings
- Every conclusion must be traceable to a specific number

For the period mix in Chapter 2, read `subscription_period_mix` from Step 02, `first_renewal_by_period` from Step 04, and `period_revenue_mix` from Step 05. Match rows by the canonical `period` key for the same project and report scope. Keep the source-specific time basis and denominator visible. Use the published `subscription_share`, `renewal_rate`, and `revenue_share` values. Preserve the unclassified period row and write `—` for any unavailable or incompatible source value. Cite the source counts and amounts in the appendix.

For Chapter 4, use Step 04's `renewal_by_ordinal` to copy each ordinal's eligible users, renewed users, and rate. Report the first actual renewal using its eligible denominator. Use Step 04's `knee` result for the reported series and include its reason when no candidate is detected. A candidate is evidence about curve shape. Use the sample size and actual adjacent rate changes to decide whether it supports a business conclusion.

In Chapters 5 and 6, preserve the precision of each payback result from the source step. Use the confirmed warning threshold from the resolved mapping. An observed upper bound beyond the threshold supports a warning only when the available observations establish that payback had yet to occur by the threshold.

### 7.3 Special requirements for the executive summary

Chapter 1 is the first thing the customer reads; it **must**:

1. **Lead with conclusions** — 3-4 key findings, each = symptom + number + impact
2. **Ratings must be justified** — every 🟢/🟡/🔴 is followed by specific numbers and a comparison against thresholds
3. **Actions must be executable** — every action includes priority, expected impact, and a verification metric
4. **No rating when the sample is insufficient** — mark `— Sample too small (n=12)`

The rating criteria are in `methodology.md` Section 4; the three requirements for action recommendations are in Section 5.

### 7.4 Mechanical assembly and final check

After assembly, check item by item:

| Check | Pass standard |
|---|---|
| Placeholder residue | Run `python3 scripts/check_report_residue.py --template references/templates/report_template.md --report <workspace_dir>/final_report.md`; it must return exit code 0. The check reads the actual template tokens, including long narrative prompts and the localization marker. |
| Legitimate brace exceptions | Fenced code examples and SQL parameters such as `${param}` can retain literal braces. |
| Chapter completeness | All eight chapters present, section headings matching the template |
| Missing markers | All Data Missing items listed in Chapter 8 |
| Conventions description | Chapter 7 fully lists every choice in `conventions.json` plus `degraded_items` |
| Numbers traceable | Spot-check 3 conclusions and confirm the numbers can be found in the input files |
| No fabrication | Spot-check missing items and confirm they are filled with `—` rather than a number |

> ⚠️ **Chapter 7 is a deliberate design and must not be omitted.** The customer's business stakeholders will certainly check the report's numbers against their own backend; proactively disclosing the convention boundaries avoids trust problems.

### 7.5 Output

Write `{{workspace_dir}}/final_report.md`.

Optional: ask the user whether to publish to Lark (using the `lark-doc` skill). **By default only the local Markdown is produced.**

## Acceptance Criteria

- [ ] At least four modules succeeded, including Step 02 with a passing consistency result for the report baseline
- [ ] Blocks filled **serially** in the 7.2 order, the executive summary written last
- [ ] All eight chapters present, with headings matching `report_template.md`
- [ ] Every placeholder replaced; missing values filled with `—`, never `0`
- [ ] `check_report_residue.py` run and **PASSED (exit code 0)** — not replaced by a self-written `{{` search
- [ ] Chapter 7 lists every `conventions.json` choice plus every `degraded_items` entry
- [ ] All Data Missing items listed in Chapter 8
- [ ] Three conclusions spot-checked against the input files; no deriving, estimating or fabricating
- [ ] Every 🟢/🟡/🔴 rating backed by a number and a threshold comparison; insufficient samples marked as such
- [ ] `final_report.md` written to `{{workspace_dir}}`

---

## Status Output

| Status | Condition |
|---|---|
| `STEP_SUCCESS` | Report generated and the final check fully passes |
| `STEP_ERROR` | There are Data Missing items but the report was generated (listed in Chapter 8) |
| `STEP_FATAL` | Fewer than four successful modules, a missing or failed baseline check, placeholder residue, or incomplete conventions |
