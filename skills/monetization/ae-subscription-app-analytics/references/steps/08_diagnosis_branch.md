# Step 08: Convention Diagnosis Branch

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> ## 🛑 Evidence chain requirement
>
> **A diagnostic conclusion must come with a reproducible evidence chain** — every conclusion needs its corresponding controlled experiment and result.
> **Do not draw conclusions from speculation.** When the root cause cannot be found, say plainly that it is "not located" and list the possibilities already ruled out.

## Objective

When any of the following occurs, locate the root cause of "the numbers are wrong":

- The customer reports that some metric is abnormal (active subscriptions are 0, the renewal rate does not add up, some channel vanishes for an entire month)
- The feasibility self-check in Step 01 fails
- The self-consistency check in Step 02 fails
- The user says "the numbers are wrong" at any moment

**This step is a branch, not the trunk.** It can be triggered independently of Steps 02-07, and can be jumped into from any step.

## Input

- The symptom as described by the user
- The current run's `project_profile.json`, `conventions.json`, and `project_mapping_resolved.md`, when confirmed
- [../anomaly_patterns.md](../anomaly_patterns.md)
- The raw event table (gather evidence with a hand-written SQL query)

## Output

- `{{workspace_dir}}/diagnosis_report.md`

---

## Execution Steps

### 8.1 Pin down the symptom

First ask three things clearly; **do not rush into investigating**:

1. **Which metric is wrong** (the specific metric name)
2. **What was expected, and what was actually seen** (concrete numbers are best)
3. **Where it was observed** (time range, dimension filters, which report/dashboard)

```
Please provide:
1. Which metric? (e.g. "active subscription count")
2. Expected value vs actual value? (e.g. "there should be several thousand, the report shows 0")
3. Where did you observe it? (time range + dimension filters + location)
```

When diagnosis starts independently, validate the project scope and create a private run directory using the working-directory rules in SKILL.md. Confirm the inputs needed for each diagnostic query and keep any provisional findings inside that run. Write the confirmed configuration artifacts only after Step 01 summary confirmation.

### 8.2 Investigate in the general order

**Follow this order strictly, do not skip steps, and do not suspect the SQL first thing:**

```
1. Driving table    —— who is the main table determines "when an entire row disappears"
2. JOIN side        —— whether the relation key is broken, whether normalization is in sync
3. Query/presentation layer —— filters, parameter control expressions, default ranges
4. Raw events       —— only when all of the above check out should you suspect the data source itself
```

> ⚠️ In practice, a great many conclusions of "the SQL is broken" end up landing on the choice of driving table, the JOIN direction, or a presentation-layer filter.
> And do not stop once you have verified at the SQL layer that "it can produce correct data" — the data failing to appear may happen at the **presentation layer**.

### 8.3 Match against the pattern library

Compare against the six pattern classes in `anomaly_patterns.md`:

| Pattern | Trigger signal | Priority investigation condition |
|---|---|---|
| 1 Point-in-time snapshot vs full history | Metrics over a historical range are clearly too low | The customer says "the historical data is wrong" and the recent period looks normal |
| 2 Wrong cohort source | The self-computed cohort does not match the platform tag | The customer says "the grouped user counts are wrong" |
| 3 Driving table + JOIN direction | An entire row for a channel/product disappears | The customer says "a certain channel has no data" |
| 4 Filter meeting NULL | SQL produces data but the report does not show it | The customer says "the SQL has numbers, the dashboard does not" |
| 5 Normalization out of sync | All metrics for a dimension drop to 0 | The customer says "a dimension suddenly went to zero" |
| 6 Upstream passback pipeline break | A channel vanishes for a whole month with no error | The customer says "a channel has no data for a whole stretch of time" |

**Several patterns may match at once** — verify them one by one, and do not treat the first match as the sole root cause.

### 8.4 Run controlled experiments

Each pattern has its corresponding diagnostic technique (see `anomaly_patterns.md`). **Controlled experiments are mandatory; observation alone is not enough.**

Shared requirements for controlled experiments:

- **Set up a control group** — change one variable, keep everything else fixed
- **Verify that the experiment itself is valid** — for example, in Pattern 1, when the observation point sits at the end of the data, truncating it before and after should leave results almost identical; if there is a large difference there too, the experiment design is flawed
- **Record the numbers before and after the experiment** — write them into the evidence chain

### 8.5 Output the diagnostic report

```markdown
# Convention Diagnostic Report

**Symptom**: <user's description + specific numbers>

**Matched pattern**: Pattern N (<pattern name>)

**Root cause**: <mechanism explanation>

**Evidence chain**:
1. <controlled experiment 1: what was done + result>
2. <controlled experiment 2: what was done + result>

**Fix**: <an executable fix>

**Verification**: <how to confirm it is fixed>

**Responsibility boundary**: <fixable on the analytics platform side / requires upstream cooperation / requires the business to confirm the convention>
```

**"Responsibility boundary" is mandatory** — some problems cannot be fixed on the analytics platform side (such as the upstream pipeline break in Pattern 6), and stating that faithfully is more valuable than offering a fix that cannot be carried out.

### 8.6 Return to the trunk or stop

```
[1] Back to pipeline — if Step 01 is confirmed for this run, restart the affected step. After a baseline failure or any change to its inputs or conventions, rerun Step 02 and require a passing check for the regenerated baseline before report assembly. If Step 01 is unconfirmed, return there first.
[2] Re-confirm conventions — the convention was misunderstood, return to Step 01 to confirm it again
[3] Conclude — end after outputting the diagnostic report (when the user only wants the diagnosis, not the full analysis)
```

The diagnostic report may be **appended to Chapter 7 of `final_report.md`** (as a "convention health check" subsection).

---

## When the root cause cannot be found

**Say plainly that it is "not located", and list the possibilities already ruled out.** Do not speculate just to produce a conclusion.

Format:

```
**Conclusion**: The root cause could not be located.

**Ruled out**:
- Field mapping (verified that X and Y point to the correct fields)
- Period resolution (verified that the expiration time calculation for Z is correct)
- ...

**Next-step recommendation**: <which side needs to cooperate, what information is needed>
```

## Acceptance Criteria

- [ ] Symptom pinned to a specific metric, expected vs actual, and where it was observed — **before** any investigation starts
- [ ] Investigation followed the fixed order: driving table → JOIN side → query/presentation layer → raw events
- [ ] Pattern library matched; when several patterns match, each is verified rather than the first one adopted
- [ ] At least one controlled experiment run — one variable changed, everything else held fixed
- [ ] Experiment validity checked (for Pattern 1, the near-end-point control)
- [ ] Numbers before and after each experiment recorded in the evidence chain
- [ ] "Responsibility boundary" present in the report
- [ ] If the root cause is not located: stated plainly as "not located" with the ruled-out list — no speculation, no forced conclusion
- [ ] `diagnosis_report.md` written to `{{workspace_dir}}`, and the 8.6 return path asked

---

## Status Output

| Status | Condition |
|---|---|
| `STEP_SUCCESS` | Root cause located and a verifiable fix provided |
| `STEP_EMPTY` | Root cause not located (output the ruled-out list and state so faithfully) |
| `STEP_FATAL` | The symptom cannot be reproduced (the user needs to supply more information) |
