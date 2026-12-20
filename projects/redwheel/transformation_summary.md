# Transformation summary

How `raw/` became `solver_inputs/`. The script is `transforms/redwheel.py`; running it
again gives identical files. Assumptions follow the analysis notebook, and each one is
marked **Assumption** below so it's clear what the data says and what's inferred.

## Files created

| file | rows | what it holds |
|---|---|---|
| `settings.csv` | 1 | Plan start 2026-09-07 |
| `item_location.csv` | 20 | 10 SKUs at `RENO-FG` (genesis) and `CMH-DC`, with snapshot stock |
| `lanes.csv` | 40 | `RENO-FG` → `CMH-DC` → one customer node per channel |
| `capacity.csv` | 1,210 | Weekly build capacity per SKU at `RENO-FG`, 2026-09-07 to 2028-12-25 |
| `demand.csv` | 3,886 | 256 backlog lines and 3,630 forecast lines, by Monday week |
| `demand_detail.csv` | 3,886 | Reference only: channel, backlog or forecast, and source file for each demand line |
| `sku_master.csv` | 10 | Reference only: SKU attributes, line and capacity share |

The solver reads the first five. It ignores the two reference files. Their `demand_id`
matches the IDs in the solver outputs.

## Network

**Assumption:** no file has lanes or ship-from locations. The network follows the notes:

`RENO-FG` (makes every SKU) → `CMH-DC` (7 days, assumed) → `CUST-DTC`, `CUST-DEALER`, `CUST-COMMERCIAL` (0 days)

- **Customer nodes:** one per channel, so results show the channel. Their 0-day lanes mean a
  demand's `need_date` is the date it has to leave the DC.
- **Dealer stock:** the 2,000 units dealers report aren't counted as
  supply. That stock has already been sold to dealers.

## Supply

| location | units on hand | source |
|---|---|---|
| `RENO-FG` | 1,965 | `plant_inventory_snapshot.csv` |
| `CMH-DC` | 1,035 | `plant_inventory_snapshot.csv` |

## Demand

| channel | node | open order units | of which past due | forecast units in plan | forecast after 2028-12-25 (left out) |
|---|---|---|---|---|---|
| dtc | `CUST-DTC` | 2,136 | 2,136 | 28,142 | 13,129 |
| dealer | `CUST-DEALER` | 2,878 | 2,005 | 38,557 | 17,744 |
| commercial | `CUST-COMMERCIAL` | 917 | 371 | 12,923 | 5,304 |

- **Open orders only:** fulfilled orders are history, not demand. That includes
  12 orders marked fulfilled with a ship date after
  2026-09-07.
- **Need date (Assumption):** DTC uses the order date, dealer uses the requested ship date,
  and commercial uses the need-by date.
- **Past-due backlog:** it keeps its original week, so the solver reports it as late.
- **Forecast (Assumption):** it's added on top of the backlog. Weeks after the capacity plan
  ends (2028-12-25) are left out, because nothing can be built for them.
- **Weekly lines:** everything is grouped into Monday weeks. Backlog and forecast stay on
  separate lines, and `demand_detail.csv` records which is which.

## Capacity

**Data says:** capacity is weekly per line (class × trim), not per SKU, and it has no
location.

- **Location (Assumption):** all capacity is at `RENO-FG`.
- **Split by SKU (Assumption):** the engine limits capacity per SKU, so each SKU gets a fixed
  share of its line's weekly capacity, equal to its share of the line's demand in the plan.
  Rounding keeps each week's total equal to the line's capacity.

| line | SKU shares |
|---|---|
| mtb/base | RW-9324 (18.9%), RW-9901 (81.1%) |
| mtb/carbon | RW-4418 (42.0%), RW-6416 (25.1%), RW-9304 (32.9%) |
| road/base | RW-7298 (37.5%), RW-9835 (62.5%) |
| road/carbon | RW-1378 (25.2%), RW-2984 (42.4%), RW-3980 (32.4%) |

## Known limits

- **Capacity can't move between SKUs:** a fixed split means unused capacity for one SKU
  can't be given to another SKU on the same line.
- **Orders aren't ranked ahead of forecast:** the engine fills demand by need date, so open
  orders only go first when they're due first. Your notes want all orders before forecast.
- **Weeks-of-supply targets (road 8 weeks (2026–2027), 10 weeks (2028); MTB base 12 weeks; MTB carbon 15 weeks):** these aren't inputs yet. The engine fills
  demand, but doesn't build stock up to a target.
- **The July 2027 road carbon spike:** it exceeds capacity in those weeks. The engine can
  only pre-build for it if earlier capacity is left over, and any it can't cover shows as
  late.
