# Scenario summary: no_late_builds

Plan start **2026-09-07**. 3,886 demand lines for 85,553 units.

> **Building late not allowed.** Production only used capacity on or before each
> demand's need date, so demand that capacity couldn't meet in time is unfilled
> rather than late. Past-due demand can't be built at all, so it's unfilled unless
> stock covers it. Late units here come from lead times and stock.

![Fill rate](run_summary.png)

## Results

| measure | value |
|---|---|
| Fill rate | 94.5% |
| On-time rate | 93.5% |
| Units on time | 80,028 |
| Units late | 816 |
| Units unfilled | 4,709 |
| Planned shipments | 4,705 |
| Units shipped (all lanes) | 161,358 |
| Capacity | constrained |
| Building late | not allowed |

## Demand lines by status

A line is late if any of its units arrive late, so these units don't match the results above.

| status | lines | units |
|---|---|---|
| on time | 3,656 | 79,966 |
| late | 42 | 757 |
| partly filled | 9 | 358 |
| unfilled | 179 | 4,472 |

## Capacity

Over capacity is the capacity used above what's available. Only an unconstrained run can go over.

| resource | capacity | used | used % | peak day used | over capacity | dates over |
|---|---|---|---|---|---|---|
| MTB-BASE | 16,505 | 9,279 | 56.2% | 130 on 2026-09-14 | 0 | 0 |
| MTB-CARBON | 64,535 | 39,225 | 60.8% | 552 on 2028-02-07 | 0 | 0 |
| ROAD-BASE | 14,795 | 9,967 | 67.4% | 142 on 2026-12-28 | 0 | 0 |
| ROAD-CARBON | 27,315 | 20,078 | 73.5% | 230 on 2026-09-07 | 0 | 0 |

## Weeks of supply

WOS targets from `wos.csv` were turned into quantities from need dates: a target's quantity is the forward demand that needs to leave its location in the `wos` weeks after the target's week (need date less the lead times still ahead). Demand already past due at the plan start isn't counted, because stock on hand goes to that backlog first, so targets are net of backlog. Those quantities were then planned like demand, as lines with `demand_id` **WOS**, and they use capacity. Each WOS line is the rise in the target since the last one. When a target falls, the stock above it is released for other demand. **Held** is WOS stock already at the location on the target date; WOS units built late only count once they arrive. The results above count real demand only. `wos_targets.csv` has every target.

![Weeks-of-supply targets](wos_targets.png)

| measure | value |
|---|---|
| Targets | 1,210 |
| WOS lines planned | 454 |
| WOS units | 18,760 |
| WOS units on time | 13,439 |
| WOS units late | 262 |
| WOS units unfilled | 5,059 |
| Units released by falling targets | 13,701 |

| item | location | targets | average target | average held | target held |
|---|---|---|---|---|---|
| RW-1378 | CMH-DC | 121 | 368 | 298 | 81.0% |
| RW-2984 | CMH-DC | 121 | 615 | 480 | 78.0% |
| RW-3980 | CMH-DC | 121 | 431 | 319 | 73.9% |
| RW-4418 | CMH-DC | 121 | 1,978 | 1,549 | 78.3% |
| RW-6416 | CMH-DC | 121 | 1,187 | 940 | 79.2% |
| RW-7298 | CMH-DC | 121 | 260 | 224 | 86.1% |
| RW-9304 | CMH-DC | 121 | 1,490 | 1,105 | 74.2% |
| RW-9324 | CMH-DC | 121 | 214 | 214 | 100.0% |
| RW-9835 | CMH-DC | 121 | 432 | 339 | 78.5% |
| RW-9901 | CMH-DC | 121 | 842 | 622 | 73.9% |

## Inputs used

| input | count |
|---|---|
| Demand lines | 3,886 |
| Item-locations with stock | 17 (3,000 units) |
| Genesis item-locations | 10 |
| Lanes | 40 |
| Capacity resources | 4 |
| Capacity days | 484 |
| Item-locations made on a resource | 10 of 10 genesis |
| WOS targets | 1,210 |

## Output files

| file | what it holds |
|---|---|
| `demand_fulfillment.csv` | On-time, late and unfilled units for each demand line |
| `production_plan.csv` | The build plan: units made by location, resource, item and production end date |
| `planned_shipments.csv` | Every shipment: lane, ship and arrival dates, units |
| `item_location_pegging.csv` | Which supply source each demand line's units came from |
| `capacity_utilization.csv` | Capacity used on each resource and day |
| `wos_targets.csv` | Each WOS target as a quantity, the WOS line planned for it, and stock held |
| `inventory_report.csv` | Projected stock for each item-location, week by week |
| `run_summary.csv` | The headline numbers in Results |
