# capacity_plan.csv

Weekly build capacity by production line.

| | |
|---|---|
| Rows | 484 (121 weeks × 4 lines) |
| Weeks | 2026-09-07 to 2028-12-25, every Monday, no gaps |
| Grain | Week × `class` × `trim` (not SKU) |

**Columns:** `week_start`, `class` (road/mtb), `trim` (base/carbon), `capacity_units`

**Notes**
- The 4 lines are road base, road carbon, MTB base and MTB carbon. The plan has to split each line's capacity across its 2–3 SKU sizes.
- Capacity changes over time, mostly in Q3 2027 and Q3 2028:
  - MTB carbon rises from 375 to 875 a week.
  - MTB base rises from 130 to 145.
  - Road base falls from 150 to 75.
  - Road carbon falls from 230 to 215.
- No location is given; assumed to be the Reno plant.

![Weekly capacity](../charts/capacity_weekly_by_line.png)
![Capacity vs forecast](../charts/capacity_vs_forecast_by_line.png)
