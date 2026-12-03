---
name: ae-chart-chooser
version: 1.0.0
description: "Triggered when the user wants to build a report or dashboard: identify the analysis intent, pick the right AE/TE model, and choose the right chart type to display it. Accepts a business question (trend, comparison, composition, distribution, retention, funnel, path, attribution, ranking, heatmap) plus data characteristics; returns the recommended model (event, retention, funnel, distribution, path, attribution, rank_list, heat_map, sql) and chart type with rationale, alternatives, and anti-pattern warnings. Covers ThinkingEngine (TE) chart capability across models: event graphShape (L0 line, L1 bar, L3 stacked area, L9 cumulative line, L11 pie), funnel graphShape (L1), and known native forms. NOT for visual styling, color, or layout — delegate those to the dataviz skill."
triggers:
  - chart type
  - chart chooser
  - which chart
  - what chart
  - 图表选型
  - 什么图
  - 用什么图
  - 折线图
  - 柱状图
  - 饼图
  - 散点图
  - graphShape
metadata:
  language: en
  domain: analytics
  methodology: chart-type-selection
  skills:
    - dataviz
  tools:
    - Bash
---

# Chart Chooser v1.0

Decide the model and the chart for a report request, and say why — before
building anything. Three steps: (1) read the analysis intent, (2) pick the AE
model that answers it, (3) pick the chart type that model can actually display.

## Use This Skill When

- Building a report or dashboard from a business question.
- Deciding which AE model and which chart type fit an analysis request.
- A chart or model choice is questioned ("why a line chart?", "should this be
  a retention report?").
- Mapping a TE/analysis question to a model and its `graphShape`.

## Directory Guide

| Path | Purpose | Read when |
|------|---------|-----------|
| `scripts/choose_chart.py` | Deterministic chart-type lookup table | You want a machine-checked recommendation |
| `scripts/validate_selection.py` | Validation gate for a recommendation | After producing a recommendation |
| `references/chart-catalog.md` | Per-chart guidance (use/avoid/alternatives) | You need detail on a specific chart |
| `references/te-graphshape.md` | TE event-analysis graphShape mapping (L0/L1/L3/L9/L11) | The destination is a TE event report |
| `references/ae-model-capability.md` | What each AE model can actually save (chart field vs native form) | Non-event AE model, or scatter/table is wanted |

## Programmatic Guards

The following constraints are enforced by scripts, not by memory:

| Guard | Script | Trigger | Behavior |
|-------|--------|---------|----------|
| Required inputs present | `scripts/choose_chart.py` | Step 1 | Missing `intent`/`data_type`/`n_series`/`n_points` -> exit 1 |
| Input values legal | `scripts/choose_chart.py` | Step 1 | Unknown enum value -> exit 1 |
| Recommendation legal | `scripts/validate_selection.py` | Step 2 | Missing `primary`/`rationale` or non-canonical chart -> exit 1 |

## Style Conventions

1. **Intent first.** Never pick a chart from the data type alone; ask what
   relationship the reader must see.
2. **Say why.** Every recommendation ships with a one-line rationale; "it is
   the default" is never a rationale.
3. **One primary, named alternatives.** Give the single best chart, then
   alternatives for the runner-up cases.
4. **Surface anti-patterns.** When a common-but-wrong chart fits the words the
   user said, call it out explicitly.
5. **Delegate styling.** This skill picks the type; color, layout, and visual
   design belong to the `dataviz` skill.

## Top-Level Flow

| # | Step | Output | Validation Gate |
|---|------|--------|-----------------|
| 0 | Extract intent & data shape | intent, data_type, n_series, n_points | `scripts/choose_chart.py` missing-input check |
| 1 | Select chart | recommendation JSON | Lookup exits 0 when applicable; otherwise select manually |
| 2 | Sanity-check | recommendation JSON | `scripts/validate_selection.py` exits 0 |
| 3 | Deliver recommendation | final answer | anti-pattern review (Step 3 checklist) |

## Model Selection

First map the intent to the AE model that answers it. The chart type comes
after the model — see `references/ae-model-capability.md` for known display
examples, not an exhaustive whitelist. Missing entries mean unverified,
not unsupported; do not use them to reject another chart choice.

| Intent (the question) | Model | Display form |
|---|---|---|
| How does a metric change over time? | event | L0 line / L1 bar |
| Which category is bigger? | event | L1 bar |
| What share of the whole? | event | L11 pie (<=6) |
| How are values spread? | distribution | L4 (frontend table) |
| Do users come back? | retention | retention matrix (native) |
| How does a funnel convert? | funnel | graphShape L1 (T5 summary funnel / T1 by-day trend) |
| What paths do users take? | path | sankey (native) |
| Which touchpoint drove conversion? | attribution | attribution diagram (native) |
| What is the ranking? | rank_list | ranking table (native) |
| Where is interaction dense? | heat_map | heatmap (native) |
| Correlate two variables? | sql | result grid (frontend scatter) |

## Decision Framework

Five dimensions, in priority order. The first three decide the chart; the last
two refine it.

### 1. Intent — the relationship the reader must see

| Intent | Question it answers | Primary chart |
|--------|---------------------|---------------|
| trend | How does it change over time? | line chart |
| comparison | Which category is bigger? | column / horizontal bar |
| ranking | What is the order? | horizontal bar (sorted) |
| composition | What share of the whole? | pie (<=6) / stacked bar |
| distribution | How are values spread? | histogram / box plot |
| relationship | Do two variables correlate? | scatter plot * |
| flow | How does a process funnel? | funnel / sankey |

\* SQL query results support frontend scatter display, with one numeric value
on each of X and Y. This does not establish a CLI save field — see
`references/ae-model-capability.md`.

### 2. Data type — what the axis carries

- **time_series**: continuous, ordered axis -> line or area (trend).
- **categorical**: discrete groups -> bar, column, or pie.
- **continuous**: numeric values on both axes -> scatter, histogram, box.

### 3. Series count

- 1 series: simplest chart wins.
- 2-3 series: grouped bars or a few lines.
- many series: small multiples, a heatmap, or keep only the top few — many
  overlapping lines or thin stacked segments fail.
- many *metrics* (not just series) whose chart needs conflict: read the
  result's data table instead of forcing one chart. Source result-table layout
  and a saved dashboard table card have separate presentation contracts
  (`references/ae-model-capability.md`).

### 4. Data volume & labels

- few points (<=7): per-point comparison works (columns read well).
- many points: line, histogram, or horizontal bar.
- long labels or many categories: horizontal bar.

Readability thresholds (including the six-slice pie guideline) are recommendations,
not platform-enforced capability limits.

### 5. Audience & medium

- Executive / quick scan: the most conventional chart, no decoding burden.
- Analyst / exploration: scatter, box, heatmap are acceptable.
- Static report vs. interactive: interactivity rescues dense charts that
  would be illegible in print.

## Chart Selection Quick Reference

| If you want to... | Use | Unless... |
|-------------------|-----|-----------|
| Show change over time | line chart | few periods and per-period compare -> column |
| Compare categories | column chart | many/long labels -> horizontal bar |
| Show rank order | horizontal bar (sorted) | exact values -> table |
| Show part-to-whole | pie/donut (<=6) | more parts -> stacked bar |
| Show value spread | histogram | compare groups -> box plot |
| Correlate two variables | scatter plot | third variable -> bubble |
| Show conversion | funnel chart | branching flow -> sankey |
| Show cumulative total | cumulative chart (TE L9) | per-period values -> line/column |
| Show many metrics with conflicting needs | table (the result's data table) | one clean story -> a single chart |
| Read exact numbers | table | pattern spotting -> a chart |

## Boundary Statement

This skill is NOT applicable when:

1. The task is visual styling, color, or layout — use the `dataviz` skill.
2. The user needs a fully custom or exotic visualization (network, chord,
   geographic map) — this catalog covers common statistical/business charts.
3. The chart is already specified by the user or the platform and is correct —
   do not relitigate a good choice.
4. The real problem is data quality or metric definition — fix the metric
   before choosing its chart.
5. The question is "can AE save this chart?" rather than "which chart is
   right?" — platform capability lives in `references/ae-model-capability.md`,
   separate from the general framework.

## Degradation Strategy

When information is missing, fall back instead of guessing:

- **Intent unknown**: ask one question — "do you want to show change over
  time, compare groups, or show parts of a whole?" If the user cannot answer,
  default to the most conservative chart for the data type (line for time
  series, column for categories).
- **Data type unknown**: infer from the axis — dates/timestamps mean
  time_series; a small set of names means categorical.
- **Series/volume unknown**: assume 1 series and few points, state the
  assumption, and offer the alternative if it is wrong.
- **No chart fits cleanly**: a sorted horizontal bar or a table is the safe
  fallback; never force a pie or a radar to "look visual".

## Verification

Verify a choice before delivering:

- **Readability check**: can the reader state the takeaway in one sentence?
  If the chart needs a paragraph to explain, simplify or switch.
- **Misleading-risk check**: truncated axis, dual axis, 3D, or unsorted bars
  -> fix or flag.
- **Anti-pattern check**: pie >6 slices, line over unordered categories,
  radar >3 items -> switch to the alternative.
- **Machine check**: run `python scripts/choose_chart.py ...` only for intents
  its lookup covers; native-model/manual choices skip it. In both cases run
  `python scripts/validate_selection.py ...`; exit 0 is required.

## Global Conventions

- Status codes: SUCCESS / EMPTY / ERROR / FATAL; scripts exit 0 or 1.
- Canonical chart names come from `scripts/canonical_charts.py`
  `CANONICAL_CHARTS`; keep references and scripts in sync when adding a chart.
- Middle files go to the caller's workspace; this skill has no fixed workspace.

## Steps

### Step 0: Extract intent & data shape

**Output**: intent, data_type, n_series, n_points, label_length.

Determine the intent from the question or the data. If intent is not
recoverable, ask the single clarifying question from Degradation Strategy.

**Validation gate**: if you were to run
`python scripts/choose_chart.py --intent <i> --data-type <d> --n-series <s> --n-points <p>`
and a required input is missing, the script exits 1 — treat that as "inputs
incomplete, go back and ask".

### Step 1: Select chart

**Output**: recommendation JSON.

Either apply the Decision Framework by hand, or run the deterministic table
for one of its seven general intents. Native-model choices (e.g. retention)
and other manual choices go directly to Step 2; do not invent lookup inputs.

```bash
python scripts/choose_chart.py --intent trend --data-type time_series --n-series 1 --n-points many
```

**Validation gate**: if the lookup is used, exit 0 and `status == "SUCCESS"`
in the JSON; manual selections are checked in Step 2.

### Step 2: Sanity-check

**Output**: recommendation JSON (unchanged or corrected).

Consult `references/chart-catalog.md` for the chosen chart's "avoid when"
notes; consult `references/te-graphshape.md` if the destination is a TE report.

**Validation gate**: save the recommendation to a JSON file and run
`python scripts/validate_selection.py <file>`; exit 0 required.

### Step 3: Deliver recommendation

**Output**: final answer.

Deliver: primary chart + one-line rationale + alternatives + anti-pattern
warnings (if any). For TE, give the native `graphShape` mapping only where
known and applicable. It is reference information, not an AI-facing write
field; actual operations follow the current `ae-analysis` semantic contract.

## Output Contract

### Final deliverable

A recommendation with these fields, in prose or JSON:

- `primary`: one canonical chart name.
- `rationale`: one sentence explaining why, grounded in intent.
- `alternatives`: 1-3 runner-up charts with the condition that would switch to them.
- `warnings`: any anti-patterns the chosen chart risks.
- `graphShape` (TE reports, where applicable): native mapping for reference,
  not a raw field to send through ae-cli.

### Not delivered by this skill

- Color palettes, typography, layout, accessibility styling — `dataviz`.
- Rendering code — the caller's charting library decides that.

## Self-check

> Automated checks live in `scripts/`; run them instead of reading a checklist.
> Package regressions: `python3 -B scripts/test_chart_selection.py`.

### Pre-flight

- Required lookup inputs present, when using the lookup — `scripts/choose_chart.py` missing-input check.
- FAIL: stop and ask the clarifying question.

### Mid-flight

- Selection produced — manual recommendation or `scripts/choose_chart.py` exits 0.
- Recommendation legal — `scripts/validate_selection.py` exits 0.
- FAIL: fix the recommendation or revisit Step 0.

### Post-flight

- Takeaway is one sentence — readability check.
- No misleading encodings — truncated/dual/3D/unsorted check.
- TE native mapping is supplied only where known/applicable — `references/te-graphshape.md`.

## Pitfalls

| # | Pitfall | Impact | Fix |
|---|---------|--------|-----|
| 1 | Accepting a platform default ("it defaulted to a line chart") | chart may not match intent | run Step 0-2, not the default |
| 2 | Pie with >6 slices | unreadable, misleads | stacked or horizontal bar |
| 3 | Line chart over unordered categories | implies false continuity | column chart |
| 4 | Truncated value axis | exaggerates differences | start axis at zero |
| 5 | Dual y-axis | invites spurious correlation | two charts or index both series |
| 6 | Unsorted bars for ranking | hides the order | sort descending |
| 7 | 3D charts | distorts perception | 2D flat chart |
| 8 | Confusing frontend chart support with API save fields | invents unsupported parameters or denies an existing display | check the intended surface and current product contract |
