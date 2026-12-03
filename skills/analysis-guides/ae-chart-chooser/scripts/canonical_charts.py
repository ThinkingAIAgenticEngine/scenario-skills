"""Canonical chart names shared by choose_chart and validate_selection.

Single source of truth for the chart-name vocabulary used across this skill's
scripts. When adding or renaming a chart, update this file only.
"""

CANONICAL_CHARTS = (
    "line chart", "area chart", "column chart", "horizontal bar chart",
    "pie chart", "donut chart", "stacked bar chart", "100% stacked bar chart",
    "scatter plot", "scatter plot matrix", "bubble chart", "histogram",
    "box plot", "violin plot", "heatmap", "funnel chart", "sankey diagram",
    "radar chart", "waterfall chart", "treemap", "table",
    "cumulative line chart", "stacked area chart", "combination chart",
    "retention matrix", "attribution diagram", "ranking table",
)
