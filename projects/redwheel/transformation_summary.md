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
| `capacity.csv` | 484 | Weekly build capacity per line resource, 2026-09-07 to 2028-12-25 |
| `item_resource.csv` | 10 | Which line resource builds each SKU at `RENO-FG` |
| `wos.csv` | 1,210 | Weekly weeks-of-supply target per SKU at `CMH-DC` |
| `demand.csv` | 3,886 | 256 backlog lines and 3,630 forecast lines, by Monday week |
| `demand_detail.csv` | 3,886 | Reference only: channel, backlog or forecast, and source file for each demand line |
| `sku_master.csv` | 10 | Reference only: SKU attributes, line and resource |

The solver reads the first seven. It ignores the two reference files. Their `demand_id`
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
- **Lines are resources:** each line's weekly capacity goes into `capacity.csv` as is, and
  `item_resource.csv` maps every SKU to its line, using one unit of capacity per bike.
- **Shared capacity:** SKUs on the same line share it. Whichever demand is planned first
  (earliest need date) uses the capacity first.
- **One line per SKU (Assumption):** no SKU can be built on another line, so each has one
  resource at priority 1.

| resource | SKUs built on it | capacity units in plan |
|---|---|---|
| `MTB-BASE` | RW-9324, RW-9901 | 16,505 |
| `MTB-CARBON` | RW-4418, RW-6416, RW-9304 | 64,535 |
| `ROAD-BASE` | RW-7298, RW-9835 | 14,795 |
| `ROAD-CARBON` | RW-1378, RW-2984, RW-3980 | 27,315 |

## Weeks of supply

**Data says (road 8 weeks (2026–2027), 10 weeks (2028); MTB base 12 weeks; MTB carbon 15 weeks).** `wos.csv` has a target for every SKU in every plan week.

- **Location (Assumption):** targets are held at `CMH-DC`, the stocking point that serves
  every channel.
- **Per SKU:** each SKU gets its line's target, as the notes say WOS must be checked per SKU.
- **Year:** road bikes use 8 weeks for target dates in 2026 and 2027, and 10 from 2028.
- **The engine turns weeks into units** from need dates: the forward demand that needs to
  leave `CMH-DC` in the weeks after the target's week. Past-due orders aren't counted, because
  stock goes to them first, so targets are net of backlog. Forecast after 2028-12-25 was left out, so
  targets in the last weeks of 2028 only count demand up to that date and fall off.

## Known limits

- **Orders aren't ranked ahead of forecast:** the engine fills demand by need date, so open
  orders only go first when they're due first. Your notes want all orders before forecast.
- **The July 2027 road carbon spike:** it exceeds capacity in those weeks. The engine can
  only pre-build for it if earlier capacity is left over, and any it can't cover shows as
  late.
