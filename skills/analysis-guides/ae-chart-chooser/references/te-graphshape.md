# ThinkingEngine (TE) graphShape Mapping

TE **event-analysis** reports select their chart through the
`eventView.graphShape` field. This file maps TE's values to chart types and
gives report-building guidance. It is a platform-specific appendix to the
general decision framework in `SKILL.md`. Native codes are reference mappings,
not ae-cli write fields: for event writes, use the current `ae-analysis`
`presentation.chart_type` contract (`line`, `combo`, `bar`, `stacked`,
`cumulative`, `pie`). `stacked` means stacked area; L0 alone does not distinguish
pure line from combo. Non-total grain and series requirements follow that contract.

> This file covers the **event** model only. Other AE models use their own
> chart field (`graphShape` L1 for funnel) or known native forms — see
> `references/ae-model-capability.md`. SQL results support frontend scatter;
> do not infer platform-wide limits from this event-model mapping.
> Event graphShape is L0 line / L1 bar / L3 stacked area / L9 cumulative line / L11 pie.

## graphShape values

| graphShape | Chart type | When to use in a TE report |
|------------|------------|-----------------------------|
| `L0` | line chart | trend over a continuous time axis (many days/weeks); the TE default |
| `L1` | bar chart | comparing magnitudes across a few discrete groups or a few time periods |
| `L3` | stacked area chart | composition of a metric across groups over a continuous time axis |
| `L4` | dashboard table card | a table card on a dashboard, not an event-analysis-page chart |
| `L9` | cumulative line chart | running total over time, not per-period values |
| `L11` | pie chart | part-to-whole composition (a dimension with few values) |

> `L2` is **not** an event-model pie chart — it belongs to other models' pie
> charts (an error in earlier schema docs). Use `L11` for an event pie chart.
> Verified 2026-10-16: schema doc updated plus live `create_report` →
> `get_report_definition` round-trips for `L3`/`L9`/`L11`.

## Common TE report scenarios

| Business question | Recommended chart | graphShape |
|-------------------|-------------------|------------|
| Daily metric trend (DAU, revenue, retention) | line chart | `L0` |
| Day-by-day comparison of a metric across 7 days | column chart | `L1` |
| Channel / device / region share | pie chart (≤6 values) or horizontal bar | `L11` or `L1` |
| Cumulative revenue or cumulative users | cumulative line chart | `L9` |
| Event count comparison across categories | column chart | `L1` |
| Conversion funnel | funnel chart | built as a funnel model, not graphShape |

## How graphShape interacts with the decision framework

1. `timeParticleSize` decides the x-axis granularity (T1 = day, T2 = week,
   T3 = month). A day/week/month axis is a time series -> `L0` (or `L1` when
   there are only a few periods and per-period comparison matters).
2. A group-by dimension (channel, region) produces discrete categories ->
   prefer `L1`; use `L11` only for a small number of share-like categories.
3. The TE default of `L0` is a reasonable fallback, but "default" is not a
   reason: always check the intent and the number of points before accepting it.

## Pitfalls specific to TE reports

- `L0` with a single day (T1 over one point) renders a meaningless line —
  use `L1` or `T5` (total).
- `L11` with a dimension that has many values turns into an unreadable pie —
  switch to `L1`.
- `L9` shows cumulative values, which answers a different question than
  "per-period amount"; do not confuse the two.

## Card size (large / medium / small)

The original snapshot described large/medium/small frontend card sizes and
the defaults below; those frontend details have not been reverified here.
Card size is dashboard layout, not a source-report field:

- The report `eventView` schema has no size field; `graphShape` only selects
  the chart type.
- The `create_dashboard` / `create_report` APIs expose no card-size parameter.
- Card size defaults to medium and is changed by manual drag/resize in the
  dashboard editor.
- path (sankey) and attribution (diagram) native forms render as **large**
  cards by default; most other models default to medium. This is frontend
  behavior, not a report parameter.

If the user requests a specific card size, the frontend resize controls remain
an option. Current ae-cli also supports analysis-board card updates through
`analysis dashboard-report update --frame-size medium|large`, using the fresh
board `reports_version` from `analysis dashboard-report get`. This CLI enum
does not establish the full set of frontend sizes.
