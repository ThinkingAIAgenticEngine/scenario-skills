# Chart Catalog

Reference for individual chart types. Each entry states when to use it, when
not to, and what to reach for instead. Canonical names here must match the
`CANONICAL_CHARTS` set in `scripts/choose_chart.py` and
`scripts/validate_selection.py`.

## Line chart

- **Use when**: a metric changes over a continuous, ordered axis (usually
  time); many data points; one or a few series.
- **Avoid when**: the x-axis is unordered categories (use a column/bar chart);
  comparing exact magnitudes between a handful of items (use columns).
- **Notes**: the slope between points implies continuity, so gaps in time must
  be handled deliberately. More than ~4-5 overlapping series become unreadable.

## Area chart

- **Use when**: you want a line chart's trend plus emphasis on total magnitude
  for a single series.
- **Avoid when**: several series overlap (stacked area is a different chart);
  exact per-point values matter.
- **Notes**: the filled region draws the eye to volume, not just change.

## Column chart (vertical bar)

- **Use when**: comparing magnitude across a few discrete categories
  (roughly 2-10), short labels.
- **Avoid when**: many categories or long labels (go horizontal); showing
  trend over many time points (use a line chart).
- **Notes**: always start the value axis at zero; a truncated axis exaggerates
  differences and misleads.

## Horizontal bar chart

- **Use when**: many categories (>10), long category names, or ranking.
- **Avoid when**: the x-axis is time (use a column or line chart).
- **Notes**: the default choice for ranking; sort descending for rank order.

## Pie / donut chart

- **Use when**: part-to-whole composition with 2-6 slices that sum to 100%.
- **Avoid when**: more than ~6 slices; slices with similar values (hard to
  compare angles); showing change over time.
- **Notes**: a donut can carry a center label (the total). When in doubt, a
  bar chart is almost always safer.

## Stacked bar chart / 100% stacked bar chart

- **Use when**: composition of several categories, either with absolute
  totals (stacked) or normalized shares (100% stacked).
- **Avoid when**: comparing individual segments across groups is the goal —
  grouping (side-by-side) is clearer; many series (segments get thin).
- **Notes**: 100% stacked compares proportions but hides absolute size.

## Scatter plot

- **Use when**: relationship/correlation between two continuous variables;
  spotting clusters and outliers.
- **Avoid when**: one axis is categorical (use a bar or strip plot).
- **Notes**: color or size can encode a third variable (see bubble chart).

## Bubble chart

- **Use when**: scatter plot plus a third continuous variable encoded as
  point size.
- **Avoid when**: size differences are small or the third variable is
  categorical (use color/faceting instead).
- **Notes**: area (not radius) should scale with value; readers compare areas.

## Histogram

- **Use when**: distribution of a single continuous variable (shape, skew,
  peaks).
- **Avoid when**: comparing distributions across groups (use box/violin).
- **Notes**: bin width changes the story; try more than one binning.

## Box plot

- **Use when**: comparing distributions across several groups, especially
  with outliers and summary statistics.
- **Avoid when**: the audience does not read box plots — a violin or strip
  plot is friendlier.
- **Notes**: shows median, quartiles, and outliers; hides multimodality.

## Violin plot

- **Use when**: comparing distribution shapes across groups with richer
  density information than a box plot.
- **Avoid when**: small samples (the density estimate is unstable).

## Heatmap

- **Use when**: a two-dimensional matrix of intensity, or correlation across
  many variables.
- **Avoid when**: exact cell values matter (annotate them, or use a table);
  unordered axes that would benefit from clustering.

## Funnel chart

- **Use when**: a decreasing stage-to-stage conversion flow (e.g., signup ->
  activation -> payment).
- **Avoid when**: flows that branch or loop (use a sankey diagram).

## Sankey diagram

- **Use when**: many-to-many flows with branching and merging (traffic,
  attribution, user paths).
- **Avoid when**: a simple linear funnel (a funnel chart is simpler to read).

## Radar chart

- **Use when**: comparing a few items across several dimensions on a common
  scale (e.g., skill profiles).
- **Avoid when**: more than ~3 items (overlapping polygons); dimensions with
  different units (normalize first).
- **Notes**: area is sensitive to axis ordering — reordering changes the shape.

## Waterfall chart

- **Use when**: showing how an initial value accumulates to a final value
  through additions and subtractions.
- **Avoid when**: the sequence of steps is not meaningful.

## Treemap

- **Use when**: hierarchical part-to-whole with many categories in a compact
  space.
- **Avoid when**: comparing sibling values precisely (bar charts are better).

## Table

- **Use when**: exact values must be read, or multiple heterogeneous columns
  need lookup rather than pattern.
- **Avoid when**: the goal is spotting a pattern or trend — that is what
  charts are for.
- **Notes**: a table is a legitimate "visualization"; never force a chart when
  precision matters.
