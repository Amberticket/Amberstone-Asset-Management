# Power BI Report Specification

Power BI is a separate analytics/reporting experience, not a collection of operational dashboard alert cards.

## Visual direction
- Warm ivory canvas: #F7F3E9
- White visual cards: #FFFFFF
- Amberstone navy: #142643
- Amberstone gold: #D4B871
- Inter typography, restrained gridlines, accessible contrast and minimal shadows.

## Main report
- KPI cards: total assets, assigned assets, available stock, assets under repair.
- Donut: asset status distribution.
- Donut or treemap: category distribution.
- Horizontal bar: assets by department.
- Horizontal bar: assets by location.
- Column chart: asset age bands.
- Line chart: purchases over time.
- Bar chart: manufacturer/model distribution.
- Stacked bar: assignment status by category.

## Clickable category cards
Four navigation/filter cards:
1. Laptop
2. Desktop
3. Tabs (normalise source category values such as Tablet to this display label)
4. Printers (normalise Printer/Scanner and printer subcategories)

Selecting a card filters every compatible visual and the detailed asset table. Include a clear/reset filter control and visible selected-category state.

## Slicers
Financial year, department, location, category, status and manufacturer.

## Explicit exclusions
Do not add these four metrics to the operational dashboard:
- Assets nearing warranty expiry
- Assets not accounted for
- Assets pending return
- Assets purchased this financial year

Do not reintroduce them as default Power BI KPI cards without a separate decision.

## Data governance
Use a curated, read-only reporting model sourced from the portal database. Do not connect Power BI directly to the SharePoint workbook as the authoritative source. Respect dataset row-level security where required and do not expose employee details beyond approved access.
