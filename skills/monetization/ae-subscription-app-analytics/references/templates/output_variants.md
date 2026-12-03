# Output Variants

> `report_template.md` defines the **baseline** eight-chapter structure. This file defines the **permitted deviations** from it, keyed to the situation actually in front of you.
>
> **The baseline is the default.** Apply a variant only when its trigger condition is met, and say which variant you applied in Chapter 7 (Conventions and Data Boundaries). A reader comparing two reports from the same account must be able to tell why they differ.
>
> **Localization reminder**: this file and the baseline template are authored in English. At runtime, every heading, table header, label, and body string is rendered into `{{output.language}}`. The section *numbers* below are stable identifiers and must survive localization unchanged, so that references like "see §7.1" resolve in any language.

---

## Variant matrix

| # | Trigger | Variant | Chapters touched |
|---|---|---|---|
| V1 | Project mode is `cross_project` | Multi-product consolidation | 2, 5, 6, 7 |
| V2 | No trial mechanism detected | Trial rows removed | 2, 3 |
| V3 | Mixed monetization (subscription + other) | Revenue split | 5, 7 |
| V4 | Step 08 branch triggered | Diagnosis report replaces the health report | replaces 1-8 |
| V5 | A prior analysis exists for the same account | Period-over-period framing | 1, 2, 4, 5 |
| V6 | Audience is the customer's data team | Terminology and detail expansion | all |
| V7 | One or more groupings fall below the small-sample threshold | Suppression instead of judgment | 2, 4, 5, 6 |
| V8 | A module returned `STEP_EMPTY` or `STEP_ERROR` | Explicit gap disclosure | 1, 7, 8 |

---

## V1 — Multi-product consolidation

**Trigger**: `{{project.mode}}` is `cross_project`, or `{{prop.product}}` resolved to more than one value.

**Change**: every scale and structure table gains a product dimension, and Chapter 5's unit economics are computed per product before any aggregate is shown.

**Why**: A blended ARPU across products with different price points and different period mixes is not a meaningful number — it moves when the product *mix* moves, with no change in any product's actual economics. Reporting the blend first invites exactly that misreading.

**Requirement**: If products have different revenue-share ratios or different refund conventions, the aggregate must not be computed at all. Report per product and state in Chapter 7 that aggregation was withheld deliberately.

**Chapter 7 addition**: list which conventions are shared across products and which are per-product. Any convention resolved for one product and assumed for another must appear in `degraded_items`.

---

## V2 — No trial mechanism

**Trigger**: Step 01's model detection establishes there is no trial state.

**Change**: remove trial rows from the §7-§9 funnel in Chapter 3, and remove the trial column from Chapter 2's core metrics. State the removal in one line immediately below the funnel table, so a reader familiar with the baseline template does not read the absence as an omission.

**Do not**: render a trial row with zero or a dash. An empty row reads as "trials exist and there were none", which is a false claim about the business, not a formatting choice.

**Chapter 3 addition**: if the customer has more than one funnel path (for example, a direct-purchase path alongside a promotional path), show each separately and compare, rather than merging into a single chain that describes no real user journey.

---

## V3 — Mixed monetization

**Trigger**: `{{revenue.mixed_types}}` is populated — subscription is not the only paid mechanism.

**Change**: Chapter 5 opens with a revenue split table before any subscription-specific metric. ARPU, LTV, and ROI are computed on the subscription base only, and the report says so explicitly next to each.

**Why**: The single most damaging error in a mixed-monetization report is an LTV computed on total revenue against a CAC computed on subscription acquisition. The number looks reasonable and is meaningless. It will be used for a budget decision.

**Chapter 7 addition**: state the revenue basis, the split ratio, the refund handling, and — explicitly — that the three ratio metrics share one net-revenue basis.

---

## V4 — Incident diagnosis replaces the health report

**Trigger**: Step 08 was entered, from any of: a Step 01 self-check failure, a Step 02 consistency-check failure, or a direct customer report that the numbers are wrong.

**Change**: the output is `diagnosis_report.md`, following the diagnostic format at the end of `anomaly_patterns.md`. It **replaces** the eight-chapter structure rather than appending to it. A customer asking "why is this number wrong" does not want a scale-and-structure review first.

**Required sections**: matched pattern, symptom with numbers, root cause, evidence chain, fix, verification method, and **responsibility boundary**.

**Responsibility boundary is not optional.** Some findings cannot be fixed on the analytics platform side. Saying so plainly is more valuable than proposing a fix that cannot be executed, and it correctly directs the escalation.

**If the health pipeline already ran**: keep the existing `final_report.md` and emit the diagnosis as a separate artifact. Do not merge them — the health report's stability is what makes the diagnosis diffable against it.

---

## V5 — Period-over-period framing

**Trigger**: a prior analysis of the same account exists, with the same conventions.

**Change**: Chapter 2's core metrics table gains the comparison columns from the baseline template, and Chapters 4 and 5 lead with the direction of change rather than the level.

**Hard precondition**: the conventions must match. If the prior analysis used a different cohort source, a different cancellation semantic, or a different revenue basis, **the comparison is invalid** and must not be presented. Report the current period on its own, and state in Chapter 7 which convention changed and why the comparison was withheld.

**Why this is strict**: a convention change can move a metric by more than any real business movement in the same period. A comparison across a convention change reads as a business insight and is an artifact. This is the most common way a technically correct report misleads its reader.

---

## V6 — Data-team audience

**Trigger**: `{{output.audience}}` names a data or analytics team rather than business stakeholders.

**Change**: expand rather than simplify.

- Keep metric definitions inline at each table rather than deferring to the appendix
- State the atomic fields behind each ratio, so it can be recomputed without opening the appendix
- Retain the full convention table in Chapter 7, including points that a business reader would find incidental
- Name the cohort source, the state-truncation approach, and the driving table for each module

**Do not change**: the prohibition on hardcoding ratios. Even for a technical audience, ratios are computed centrally by `unit_economics.py` so the report and the appendix cannot disagree.

**What must not be dropped**: the one-line "what this does not cover" note in each chapter. A technical reader is the most likely to notice an unstated limitation and the least likely to forgive it.

---

## V7 — Small-sample suppression

**Trigger**: any grouping falls below `{{threshold.small_sample_n}}`.

**Change**: for those groupings, withhold the judgment rating and the derived ratios. Present the raw counts and mark the row as below threshold.

**Wording**: the baseline template's "insufficient sample (n=…)" label, rendered into `{{output.language}}`.

**Why ratios are withheld, not just flagged**: a conversion rate over eight users is a number that will be quoted. Removing the rating while leaving the ratio on the page does not prevent that. Counts invite "we need more data"; a percentage invites a decision.

**Chapter 7 addition**: list every suppressed grouping, so the reader can see the shape of what was excluded.

---

## V8 — Explicit gap disclosure

**Trigger**: any module returned `STEP_EMPTY` or `STEP_ERROR`, or fewer than five of Steps 02-06 succeeded.

**Change**: Chapter 1's header line reports the completeness ratio, and Chapter 8.2 carries the full module status table.

**Requirement**: a missing module is stated as missing for a named reason. "Chapter 6 is absent because the attribution source returned no rows for this window" is usable. An absent chapter with no explanation is not, because the reader cannot distinguish "not measured" from "measured, and unremarkable".

**Floor rule**: below four successful modules, Step 07 synthesis must not run at all. Emit the partial results with the gap named, and route to Step 08 instead of producing a report that implies coverage it does not have.

---

## Applying more than one variant

Variants compose, with two ordering rules:

1. **V4 is exclusive.** If the diagnosis branch was triggered, it replaces the report. The other variants do not apply to it.
2. **V5's precondition outranks every other variant.** If conventions changed since the prior analysis, period-over-period framing is withheld regardless of how many other variants apply.

When you apply a variant, record it in Chapter 7 by its identifier (V1-V8) and state the trigger that fired. A reader who knows the baseline should never have to infer why a report deviates from it.
