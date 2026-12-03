# Convention and Data Anomaly Pattern Library

> **Localization**: the English strings in this document are templates. Any string that reaches the end user at runtime must be rendered into `{{output.language}}` (see SKILL.md → Language Convention).

> This document is the **ammunition for the diagnostic branch (Step 08)**. When a customer reports "the subscription numbers are wrong", work through this library category by category.
>
> The six classes of patterns collected here are all **cross-customer** technical traps — unrelated to any specific customer's business conventions, and any subscription analysis project can run into them.
>
> Each pattern always has six parts: **signal / symptom / root cause / diagnostic method / fix / verification**.
>
> ⚠️ The **specific numbers, channel names and dates appearing in this document are all illustrative values**, used only to convey magnitude and mechanism; they do not represent any real project.
> When diagnosing, re-run the controlled experiment with your own project's data — the numbers can be copied, the conclusions cannot.

---

## General Diagnostic Order

```
1. First look at the driving table       —— who the main table is determines "when an entire row disappears"
2. Then check the JOIN side              —— whether the join key is broken, whether normalization is in sync
3. Then check the query/display layer    —— filters, parameter control expressions, default ranges
4. Finally go back to the raw events     —— only when everything above checks out do you suspect the data source itself
```

> ⚠️ **Do not suspect the SQL first.** In practice, a large number of "the SQL is wrong" conclusions end up landing on driving table selection, JOIN direction, or a display-layer filter.
> Nor should you stop after repeatedly verifying at the SQL layer that "it can produce correct data" —— missing data may occur at the **display layer**, and a passing SQL verification does not mean the problem does not exist.

---

## Pattern 1: Point-in-time snapshot vs full history (future-function contamination)

**Signal**: the customer says "the active subscription count for a historical range is 0" or "the historical data is obviously too low"

**Symptom**:

- When querying a recent range (observation point near the end of the data), the metric is normal
- When querying a historical range (observation point in the middle of the data), the metric is **obviously too low**, measured at up to a **2x undercount**
- Typical manifestation: for the active subscriptions in some historical range, the current computation gives 300/450, when the correct value should be 620/1470 (illustrative values, an undercount of roughly 2x)

**Root cause**:

"Active subscription" is a **point-in-time snapshot** (judgment basis = observation point), but the state is taken from the **full history**:

- The judgment point in time uses the observation point → only the state "at the moment of the observation point" matters
- But "whether it has already been cancelled" uses `MAX(cancellation time)` over the full history → **users who cancelled only after the observation point are judged as "already cancelled at the observation point"**
- Result: later cancellations change the historical state. When the confirmed rules would make those cancellations reduce active membership, the historical active count may be understated.

**Diagnostic method** (controlled experiment):

1. Find the state CTE (the block that computes "last payment time" and "last cancellation time")
2. Copy it and add a truncation condition: `event_time <= <observation point>`
3. Run the original and the truncated version over the same range, and compare the results
4. **Verify that the experiment itself is valid**: if the observation point is at the end of the data (nothing in the future can contaminate it), the truncated and untruncated results should be nearly identical —— if they still differ a lot, the problem is not the future function and you need to look elsewhere

**Fix**: add the truncation `event_time <= <observation point>` to the state CTE. Note that you should truncate **only the state computation part**; cohort attribution and the revenue window should not be affected by it.

> The data-fetching side has already made this a required item, see 2.1.1 in `steps/02_subscription_baseline.md`. The local cross-check tool `scripts/state_machine_reference.py` implements the same truncation convention.

**Verification**: use a control point at the end of the observed data. Historical differences should be explained by the state changes and their effect on active and cancelled membership under the confirmed rules.

---

## Pattern 2: Wrong cohort source

**Signal**: the cohort headcount you compute yourself does not match the platform user-tag headcount, differing by tens to hundreds

**Symptom**:

- The cohort headcount computed crudely from the event stream with `MIN(launch event)` does not agree with the headcount of the platform user tag
- The measured difference can reach **20%**, while small differences (illustrative: self-reported 1105 vs attribution 1099) are even more routine
- It does not match the grouping convention of the customer's existing reports

**Root cause**:

The platform **user tag** (such as "first launch time") is materialized according to the platform's own convention (including timezone handling, deduplication rules, daily refresh), whereas the event stream `MIN` is computed on the fly. The two follow different rules and **will never agree**.

**Diagnostic method**:

1. First check whether the project has any date-type user tags
2. For the same cohort and the same range, compute the headcount once from each source
3. A difference > 5% confirms it is a source problem

**Fix**: switch to the user tag as the cohort source. When there is no tag, fall back to the event stream `MIN`, but **you must flag the deviation risk in chapter 7 of the report**.

**Verification**: the headcount difference between the two sources goes to zero or drops to an explainable range (< 1%).

---

## Pattern 3: Driving table + JOIN direction

**Signal**: some channel/product "disappears as an entire row", or cost data "has numbers but you cannot tell whose they are"

**Symptom**:

- Some channel has **not a single row of data** for some period, even though another table clearly has data for that channel
- Or: after a FULL JOIN the total amount matches, but the extra rows have all-NULL dimensions, so you cannot tell which product/channel they belong to

**Root cause**:

**Who the main table is determines "when an entire row disappears".**

- When the "user-side fact table" is the driving table with a `LEFT JOIN` to the cost table: if some channel has no new users → no rows on the user side → **that row does not appear at all**, and no amount of money in the cost table can be seen
- Switching to `FULL JOIN` reveals the cost rows, but **if the SELECT side does not add `coalesce`**, the extra rows have all-NULL dimensions → there is cost but you cannot tell whose it is

**Diagnostic method**:

1. Confirm who the driving table is (the one after `FROM`)
2. Check the JOIN type (`LEFT` / `INNER` / `FULL`)
3. Check whether the dimension columns in the SELECT apply `coalesce` to both sides
4. Change the JOIN to `FULL` as a trial run and see what the extra rows are

**Fix**: when you need to keep rows where "only one side has data", use `FULL JOIN`, and write `coalesce(product side, promotion side)` on **every dimension column** in the SELECT.

**Verification**: the channel row that previously disappeared appears, and its dimensions are readable (not NULL).

---

## Pattern 4: Query/display-layer filter meets NULL

**Signal**: running the SQL directly returns data, but the report/dashboard shows nothing

**Symptom**:

- Running the SQL directly at the query layer, the target data exists and is correct
- But in the report/dashboard it is **completely invisible**
- Illustrative: without a filter some channel has 3 rows of data totalling 898.77; after adding an `activation count >= 0` filter → **not a single row**

**Root cause**:

**The result of `NULL >= 0` is `NULL`, not `TRUE`.** The filter `>= 0` filters out the entire row where "that column is NULL".

The "has cost, no users" rows produced by `FULL JOIN` have all-NULL product-side metrics → they are all filtered out by a seemingly harmless filter like `>= 0`.

**Diagnostic method**:

1. Check whether the report/chart layer has any filter attached (this is the layer most easily overlooked)
2. For each numeric filter, confirm whether the column it acts on can be NULL
3. Run it twice, "no filter" vs "with filter", and compare

**Fix**: keep source coverage and metric values separate. Where the report should retain channels with missing product data, include unknown rows explicitly in the presentation filter. Fill a business zero only when the source covers that channel and period and verifies zero activity. Leave derived metrics unknown when a required input is missing.

**Verification**: the intended cost rows remain visible with the filter applied. Check that the report still distinguishes observed zero activity from missing product data.

---

## Pattern 5: Normalization out of sync

**Signal**: two tables are joined on the same dimension, and after changing one place all the metrics for some dimension become 0

**Symptom**:

- A channel/dimension that was previously normal has **all its metrics driven to zero** after some change
- Yet each of the two tables viewed separately still has data

**Root cause**:

The two tables are joined through some normalized dimension field (such as channel grouping). Only one table's normalization mapping was changed while the other still holds the old values → **the JOIN breaks outright**, and all metrics for that dimension become 0.

Typical scenario: channel A is grouped into `CHANNEL_X` in table one, but is still the raw name `CHANNEL_X_VARIANT` in table two → they cannot be joined.

**Diagnostic method**:

1. Confirm which field is the join key
2. Pull the value distribution of that field from both tables and compare it, looking for values that "appear on only one side"
3. Check whether the normalization mapping is consistent on both sides

**Fix**: **the normalization mappings of the two tables must be changed in sync**. Before changing, list all affected downstream references.

**Verification**: the row count after the join matches the count before the change; the dimensions that went to zero recover.

---

## Pattern 6: Upstream reporting feed cut off

**Signal**: some channel has "no data for an entire month" for some period, yet nothing reports an error

**Symptom**:

- Some channel **disappears for an entire month** (not fewer, but entirely absent)
- No error message at all —— the surface is "the channel is gone", not "the query failed"
- Illustrative: multiple products' feeds are cut off in the middle of some month, with the cut-off dates concentrated within a few days (not tapering off, but cut cleanly)

**Root cause**:

The **data feed cut off** from the advertising/attribution platform to the analytics platform. It could be an ad account integration problem, a platform configuration change, or a broken attribution chain.

**Why it is hard to find**: when the data stops there is no error, just no new data coming in. And reports usually take "the table that has data" as the driving table, so it shows up as "the whole row disappears" rather than "an error".

**Diagnostic method**:

1. **Pull both the "channel self-reported value" and the "attribution value" fields at the same time and compare them**
   - Channel self-reported value: reported directly by the platform (such as `network_installs`)
   - Attribution value: sent back by the attribution platform (such as `installs`)
2. See whether the cut-off affects only one group or both groups
3. Pull the field details of the raw events to confirm whether it is "no data" or "data present but the field is 0"

> ⚠️ **Comparing only one group of fields will misjudge it as "the wrong field was picked".** Look at both: historically the two were never consistent to begin with (illustrative: differences on the order of self-reported 314 vs attribution 120, self-reported 318 vs attribution 81 are very common); inconsistency is the norm, and you cannot conclude from it that the wrong field was picked.

**Fix**: **the analytics platform side usually cannot fix this** —— you need to troubleshoot on the advertising platform/attribution platform side (account integration, partner configuration).

**Verification**: once the feed resumes the data appears on its own. Handling in the report: **faithfully mark the data as missing for that channel and that period**, do not substitute 0 (0 will be misread as "genuinely no conversions").

---

## Diagnostic Output Format

The diagnostic conclusion of Step 08 must contain:

```markdown
## Diagnostic Conclusion

**Pattern hit**: Pattern N (<pattern name>)

**Symptom**: <specific manifestation + numbers>

**Root cause**: <mechanism explanation>

**Evidence chain**:
1. <controlled experiment 1 + result>
2. <controlled experiment 2 + result>

**Fix recommendation**: <an actionable fix>

**Verification method**: <how to confirm it is fixed>

**Responsibility boundary**: <fixable on the analytics platform side / requires upstream cooperation / requires business confirmation of the convention>
```

**The "responsibility boundary" is a required item** —— some problems cannot be fixed on the analytics platform side (such as Pattern 6), and stating that honestly is more valuable than offering a fix that cannot be done.
