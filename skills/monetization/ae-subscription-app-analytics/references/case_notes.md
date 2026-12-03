# Reference Cases (Anonymized)

> These cases come from real subscription-analytics engagements. They are **anonymized by design**: no customer is named, and no customer's event names, property names, or field names appear anywhere in this file. That constraint is the Generality Red Line (see SKILL.md), not a stylistic preference.
>
> Everything project-specific is described through the concept placeholders defined in `config/project_mapping.md` — for example "the active-subscription metric", "the cohort date source", "the self-reported cost field".
>
> Use these to **recognize a shape**, not to copy a conclusion. The mechanism generalizes; the numbers do not.

---

## How to read a case

Each case has the same six parts, matching the six-part structure used in `anomaly_patterns.md`:

**Signal → Symptom → Root cause → Evidence → Fix → Transferable lesson**

The last part is the one that matters. Two engagements can hit the same pattern through entirely different plumbing, and the transferable lesson is usually a *question to ask*, not a *query to run*.

---

## Case A — The historical window that read two times too low

**Matched pattern**: Pattern 1 (point-in-time snapshot vs full history)

**Signal**: The customer reported that active subscriptions for a historical window were implausibly low, and in some historical windows read as zero.

**Symptom**: Recent windows looked correct. Historical windows were systematically depressed — on the order of a two-times undercount. The metric behaved as though subscriptions had been cancelled retroactively.

**Root cause**: The active-subscription metric is a **point-in-time snapshot** — its judgment basis is the observation point. But the underlying state was derived from **full history**: whether a user had cancelled was taken from the latest cancellation timestamp across all time, with no upper bound. Any cancellation occurring *after* the observation point was therefore read back into the past, and every historical window was depressed by cancellations that had not happened yet.

**Evidence**: The confirming experiment was a truncation A/B. The state CTE was duplicated with an added predicate bounding event time to the observation point, then both versions were run over the same window. The historical window rose to a plausible level while the most recent window — where no future contamination is possible — stayed essentially unchanged. That last part is what makes the experiment valid: a truncation that also moves the current window is measuring something else.

**Fix**: Bound the state computation to the observation point. Critically, the bound applies **only** to the state CTE — cohort assignment and the revenue window must not inherit it, or the fix trades one distortion for another.

**Transferable lesson**: Whenever a metric is defined "as of" some point in time, ask separately *where the timestamp comes from*. A point-in-time numerator with an all-history denominator is the single most common shape of this bug, and it is invisible in recent windows, which is exactly where teams first test.

---

## Case B — Two cohort sources that can never agree

**Matched pattern**: Pattern 2 (cohort source mismatch)

**Signal**: Cohort sizes computed in-house did not reconcile with the platform's user-tag counts. The gap was in the tens to hundreds depending on the window.

**Symptom**: Every engagement produced a slightly different cohort size for the same definition and the same window. The gap was stable rather than random, which is what ruled out a data-quality problem.

**Root cause**: The platform's user tags are materialized under the platform's own convention — timezone handling, deduplication rules, daily refresh. Computing the cohort by taking the minimum event timestamp from the event stream is an immediate calculation with different rules. The two are not two estimates of one quantity; they are two different quantities. They will never agree, and chasing the gap is wasted effort.

**Evidence**: Both sources were computed over the same cohort definition and the same window. The difference exceeded the threshold that a materialization-timing explanation could account for, which confirmed a definitional difference rather than a lag.

**Fix**: Use the user tag as the cohort source. Fall back to the event-stream minimum only when no date tag exists, and when the fallback is used, the deviation risk **must** be flagged in Chapter 7 of the report rather than quietly absorbed.

**Transferable lesson**: When two numbers that "should" match do not, the first question is not "which one is wrong" but "are these even the same quantity". A stable, reproducible gap is the signature of two definitions, not of one bug.

---

## Case C — The channel that vanished without an error

**Matched pattern**: Pattern 3 (driving table and join direction), Pattern 6 (upstream feed interruption)

**Signal**: An entire channel disappeared from the report for one month. No error was raised anywhere.

**Symptom**: The channel was not reduced — it was absent. Rows simply did not exist. Downstream, a cost table still held spend for that channel in that period, but those rows were unreachable.

**Root cause**: Two compounding mechanisms. First, the query was driven by the user-side fact table with a left join to cost, so a channel with no new users produced no rows at all — the cost side had money but no row to attach to. Second, the underlying reason the channel had no users was an **upstream feed interruption**: the attribution platform stopped delivering that channel's data to the analytics platform. A feed interruption raises no error, because the absence of new data is not a failure condition — it is indistinguishable from a genuinely quiet period.

**Evidence**: Two field groups were pulled side by side — the platform's self-reported count and the attribution count. Comparing only one would have suggested a field-selection mistake, since the two groups disagreed historically by a wide margin quite routinely. Looking at both, and then at the raw event detail, established that the interruption affected delivery itself, not field selection.

**Fix**: Structurally, switch to a full join so that single-sided rows survive, and coalesce every dimension column on both sides. Substantively, **the analytics platform cannot fix this** — the escalation belongs upstream, with the advertising or attribution platform. In the report, the correct handling is to state plainly that the channel's data is missing for that period. Substituting zero is worse than saying nothing: zero reads as "measured, and there was no conversion", which is a different and false claim.

**Transferable lesson**: An absent row and a zero row look similar in a dashboard and mean opposite things. Before concluding a channel underperformed, confirm the channel was *measured* in that period.

---

## Case D — The filter that silently deleted the rows it was meant to include

**Matched pattern**: Pattern 4 (display-layer filter meeting NULL)

**Signal**: The query returned correct data when run directly, but the report showed nothing.

**Symptom**: Running the SQL in the query layer produced the target rows with correct values. The same query, surfaced in the report, produced an empty result. The only difference was a filter that looked harmless.

**Root cause**: In SQL, a comparison against NULL evaluates to NULL, not to TRUE. A filter of the form "greater than or equal to zero" therefore removes every row where the filtered column is NULL. Rows produced by a full join for "cost but no users" have entirely NULL product-side metrics, so a filter that reads as a sanity floor silently deleted exactly the rows the join had been changed to preserve.

**Evidence**: The report was run with and without the filter. The unfiltered run showed the expected rows and a substantial total; the filtered run showed nothing.

**Fix**: Coalesce the product-side metrics to zero. Note the derived-column trap: in an expression combining two columns, a NULL operand makes the whole expression NULL, so **each operand needs its own coalesce** — wrapping the outer expression once accomplishes nothing.

**Transferable lesson**: The display layer is the most-skipped layer in the diagnostic order, and it is where a large share of "the data is wrong" reports actually terminate. Two no-filter / with-filter runs settle it in minutes.

---

## Case E — One mapping updated, the other table left behind

**Matched pattern**: Pattern 5 (normalization out of sync)

**Signal**: A dimension that had been reporting normally went entirely to zero after an unrelated change.

**Symptom**: Every metric for one dimension read zero, while each of the two source tables, inspected individually, was intact and populated. Nothing had been deleted.

**Root cause**: The two tables joined on a normalized dimension field. A reclassification was applied to one table's normalization mapping but not the other's. One side now emitted the merged label while the other still emitted the original label, so the join key no longer matched — and a broken join key presents as zeros, not as an error.

**Evidence**: The value distribution of the join key was pulled from both tables and compared. Values appeared on exactly one side, which localized the problem to the mapping rather than the data.

**Fix**: The two normalization mappings must be changed **together**, as a single unit of work. Before changing either, enumerate every downstream reference to the affected dimension, because the blast radius is the join, not the table.

**Transferable lesson**: Two tables held in sync by a transformed key are one logical object with two physical copies. Treat a change to either as a change to both, and make that a checklist item rather than a habit.

---

## Case F — The panel that was a stale copy

**Matched pattern**: Pattern 3 (driving table and join direction) — as a *propagation* failure rather than an original one

**Signal**: Two dashboards built from what was believed to be the same logic disagreed with each other.

**Symptom**: One panel had been corrected. Other panels built from a copy of it had not, and continued to report the pre-fix numbers. Separately, a time-granularity expression in the copied panels was missing a coalesce that the corrected version had, so cost was landing on blank dates.

**Root cause**: The panels were copies rather than references. The fix was applied to the original and never propagated. This is a maintenance failure rather than an analysis failure, but it presents to the customer as an analysis failure, and it undermines confidence in every number on the dashboard.

**Evidence**: The definitions were diffed across panels. The corrected panel and its copies differed in both the join logic and the coalesce handling.

**Fix**: Repair the copies, and treat "how many places does this logic live" as a question to answer **before** declaring a fix complete.

**Transferable lesson**: When a metric is wrong in one place, assume it is wrong everywhere it was copied to, and locate all copies first. The count of copies is itself a finding worth reporting.

---

## Cross-case summary

| Case | Matched pattern | The one question that would have caught it fastest |
|---|---|---|
| A | Pattern 1 | "Is this metric defined as-of a point in time, and where does its timestamp come from?" |
| B | Pattern 2 | "Are these two numbers the same quantity, or two definitions?" |
| C | Pattern 3 + 6 | "Was this channel measured in this period, or merely absent?" |
| D | Pattern 4 | "What does this filter do to NULL rows?" |
| E | Pattern 5 | "How many physical copies of this join key exist?" |
| F | Pattern 3 (propagation) | "How many places does this logic live?" |

**A note on the numbers.** Cases in this file cite magnitudes and directions only — "roughly two times low", "in the tens to hundreds". That is deliberate. A magnitude transfers between engagements; a figure does not. Re-run the comparison experiment against the current project's own data before putting any number in a report.
