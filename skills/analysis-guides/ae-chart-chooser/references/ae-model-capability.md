# AE Model Chart Capability

What chart each AE analysis model can actually save. This file reconciles the
general decision framework in `SKILL.md` with platform reality: the framework
says what chart is *right* for the intent; this file says what the platform
can *do*. The original snapshot was based on model schemas and saved reports.
The matrix records known examples, not exhaustive frontend capability limits.

Keep two layers separate:

1. **General chart selection** (`SKILL.md` + `chart-catalog.md`): the right
   chart regardless of tool.
2. **AE model capability** (this file): what each model's schema exposes.

Never present a general-framework answer as an AE capability without checking
this file first.

## Keeping this file fresh

**Last calibrated: 2026-10-16.** SQL frontend scatter was clarified by the
reviewer's screenshot on 2026-11-27; other frontend mappings were not reverified.

This file is a **snapshot**, not a live query. Chart types change rarely, so
re-querying every model on every run is wasteful and bloats the run.

- Default path: trust this snapshot; do not re-query.
- Re-query only when: the user asks for a chart not listed here; the user says
  the platform changed; or a saved report read through
  `ae-cli analysis report get` contradicts this file.
- On finding a change: update this snapshot and the `Last calibrated` date,
  then proceed.

Original snapshot sources: model schemas and saved-report round-trips. For
current execution, read `ae-analysis` references `ai_models.md`,
`report_create.md`, `report_presentation.md`, and `event_report_presentation.md`;
use `ae-cli analysis report get` for an existing report. Do not infer missing
frontend capabilities from fields absent in a CLI contract.

### Known open items

Not yet fully verified — re-check before asserting as final:

- prop_analysis `graphShape`: only `L1` is confirmed from examples; the full
  value list is not enumerated.
- Frontend render form of `L3` (stacked area), `L9` (cumulative line), `L11`
  (pie), and funnel `L1` trend: save-side round-trips are verified, but the
  actual browser rendering has not been eyeballed. Do not claim the visual
  form is confirmed until a report is opened in the frontend.

## Capability matrix

| modelType | Chart field | Values / native form | Table? | Notes |
|-----------|-------------|----------------------|--------|-------|
| event | `graphShape` | L0 line / L1 bar / L3 stacked area / L4 dashboard table card / L9 cumulative line / L11 pie | `rowSpanType` (row-span style) | no scatter |
| retention | — | native: retention/churn matrix table | native table | `rtnRateOrNum` R0 rate / R1 count |
| funnel | `graphShape` | L1 funnel (T5 summary funnel / T1 by-day trend) | — | schema docs say `chartType` 0/1, but it does NOT persist; the real field is `graphShape` |
| distribution | `graphShape` | L4 in QP; frontend renders a table by default | default view is a table | schema lists only L4 |
| sql | — | SQL result grid; frontend scatter supported | native grid | scatter X and Y each require one numeric value; CLI display-write fields are not established by this UI support |
| interval | — | native: interval histogram | — | — |
| path | — | native: path / sankey | — | — |
| attribution | — | native: attribution diagram | — | first / last / linear |
| prop_analysis | `graphShape` | L1 bar seen in examples; full list not enumerated | — | user-property analysis; `quota` must be a user property — cannot aggregate event metrics (e.g. pay amount) |
| rank_list | — | native: ranking table/list | native table/list | — |
| heat_map | — | native: heatmap | — | xProp / yProp must be numeric; needs real x/y coordinate props (e.g. click position) — most projects only have screen width/height, so confirm data exists before choosing |

## Key facts

### graphShape is not universal

Only three models expose `graphShape`, and their value ranges differ:

- event: L0 line, L1 bar, L3 stacked area, L4 dashboard table card, L9 cumulative line, L11 pie.
- distribution: L4 in the QP, but the frontend renders a table by default.
- prop_analysis: L1 bar appears in examples; the full list is not enumerated.

funnel uses `graphShape` (L1 = funnel chart), not `chartType` (the documented
`chartType` field does not persist).

The original snapshot found no generic chart-type field for retention, sql,
interval, path, attribution, rank_list, or heat_map. This does not prove they
have only one frontend view: retention/funnel trends and property-analysis pie
options are described in the current `ae-analysis` `report_presentation.md`.
Unknown display choices remain unverified, not prohibited.

### SQL results support frontend scatter

The reviewer's SQL-chart screenshot confirms scatter selection for SQL query
results, with one numeric value required on each of X and Y. Preserve that
frontend recommendation; do not force an external chart or a table fallback.
A missing `graphShape`/CLI field does not negate frontend support, and frontend
support alone does not establish which API parameter persists the choice.
Check the current execution contract rather than inventing one.

### Distinguish result-table view, layout, and dashboard card

The original snapshot found no `graphShape` value for the event analysis-page
"table" toggle. `L4` is a savable *dashboard table card*, a distinct form,
not an event-analysis-page chart. retention and rank_list have native tables.

The original frontend toggle experiment left `graphShape=L0` unchanged; this
does not establish that all table settings are unsavable. Current ae-cli uses
source `presentation.table_layout=date|event|group` for result-table layout,
while an event card uses `analysis dashboard-report update --chart-type table`.
Do not send source `presentation.chart_type=table` or raw `L4` fields.

So when a report has many metrics whose chart needs conflict, the honest
guidance is: read the result's data table (event analysis always pairs the
chart with a table) rather than forcing one chart type.

## Guidance when building an AE report

1. Identify the model first; the model decides which chart field (if any) is
   available.
2. For event analysis: choose L0/L1/L3/L9/L11 by intent and point count
   (`te-graphshape.md`).
3. Funnel native-code mappings are background information; author definitions
   through the current funnel contract, not raw `graphShape` or `chartType`.
4. For other models, use known native forms as starting recommendations, not
   an exclusive whitelist. Confirm an unlisted choice instead of rejecting it.
5. SQL results can use frontend scatter; heterogeneous metrics may use the
   result table. Distinguish frontend support from supported API write fields.
