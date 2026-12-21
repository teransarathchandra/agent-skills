# Dashboards and data products

A dashboard is an information and interaction system, not a page. It succeeds when the person using it notices what matters, understands why, and acts, quickly and repeatedly, often for hours. It should feel engineered: aligned, consistent, honest, calm. It should not feel like a marketing page with charts in it.

If the built-in `dataviz` skill is available, load it too when drawing charts; this file decides what to show and how the product is structured, `dataviz` details chart mechanics.

## Method

1. **List the questions.** What does each user role need to know, how often, and what do they do next? ("Which shipments are late right now, and why?" "Are we on track for the month?") Every view answers named questions. A widget that answers none is removed.
2. **Rank by frequency and consequence.** The most frequent, most consequential question gets the most prominent, fastest-to-read position.
3. **Pick the form per question** (table below). Default to a table when users need exact values or need to act on items.
4. **Define the data relationships and drill paths.** Summary → list → item detail; filters that persist across views; links between related entities.
5. **Design the states:** live, stale, empty, loading, partial, error, no permission.
6. **Then style it** within the product's direction. Dashboards still have an identity: through type, numerals, status vocabulary, colour restraint and precision, not decoration, unless the person's asks and anchors set a louder level (product.md); then the data still comes first and stays legible.

## Choosing the form

| Question shape | Usually best |
|---|---|
| Exact values, many items, act on rows | Table |
| One number now, and is it OK | Compact figure with comparison (target, previous period) and status |
| Change over time | Line chart (bars for discrete periods) |
| Compare categories | Horizontal bar chart, sorted |
| Part of a whole, few parts | Stacked bar; a pie or donut only for two or three parts |
| Distribution | Histogram or box plot |
| Relationship between two measures | Scatter plot |
| Where | Map, only when location matters to the decision |
| Status of many things | Status list or grid with text labels, not colour alone |

A chart is justified when the shape of the data answers the question faster than the numbers would. Otherwise use the numbers.

## Headline figures

- Prefer a compact summary strip (label, value, comparison, status) over a row of large cards.
- Each figure needs context: against target, previous period or normal range. A bare number is not information.
- Show only the figures a decision depends on; four identical KPI cards with sparklines is a template (patterns.md).

## Tables

Tables are usually the most important component in a data product.

- Numerals follow typography.md's numeral and format rules and are right-aligned; text is left-aligned; headers align with their column's content.
- Row height options: compact for experts, comfortable by default. Zebra striping or row dividers; usually one is enough.
- Sticky header; sticky first column when wide. Sortable columns show sort direction. Truncation shows the full value on hover and focus.
- Row actions appear on hover and are always reachable by keyboard; bulk actions appear when rows are selected.
- Empty table: say why it is empty and what to do. Filtered to nothing: show the active filters and a reset.
- Small screens: reduce to key columns with row detail on tap, or allow horizontal scroll with a sticky first column.

## Filters, search and navigation

- Global filters (date range, region, team) live in one predictable place and visibly apply to everything they affect.
- Active filters are always visible and removable; filter state persists in the URL so views can be shared.
- Search is scoped and says so.
- Navigation is persistent, shows the current location, and groups views by user task rather than by data source.
- Contextual actions sit next to the data they act on, not in a distant toolbar.

## Status and colour

- A small status vocabulary used everywhere (for example On time, At risk, Late, Unknown), each with a colour, an icon or shape, and a word. Colour alone never carries status. Check the status and series colours with `atelier.py vision` before building, and capture with `--vision` ([evidence.md](evidence.md#colour-vision)).
- Keep most of the screen neutral, so status colour stands out when it appears. If everything is coloured, nothing is.
- Chart series colours come from the data palette (color.md), assigned consistently: the same entity has the same colour in every chart.

## Density with legibility

- Compact, not cramped: smaller type steps and tighter spacing, but a minimum body size around 13–14px and clear grouping.
- Align panels to a shared grid so edges line up across the whole screen.
- Remove chart junk: heavy gridlines, 3D, shadows, legends that could be direct labels.

## Live data and time

- Show data freshness ("Updated 2 min ago") and what happens when it is stale.
- Updates do not shift layout or steal focus; highlight changed values briefly.
- Time zones are explicit when users span them.

## Verify on render

- Every view's named questions can be answered from the screenshot.
- Numerals align in every table column; units are consistent.
- Empty, loading and error states were rendered at least once (use sample states).
- Status is readable in greyscale.
- At 1024 the main table remains usable; at 390 the essential view still works.
