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
| Fill rate | 94.4% |
| On-time rate | 93.4% |
| Units on time | 79,920 |
| Units late | 816 |
| Units unfilled | 4,817 |
| Planned shipments | 4,726 |
| Units shipped (all lanes) | 161,844 |
| Capacity | constrained |
| Building late | not allowed |

## Demand lines by status

A line is late if any of its units arrive late, so these units don't match the results above.

| status | lines | units |
|---|---|---|
| on time | 3,654 | 79,832 |
| late | 42 | 757 |
| partly filled | 9 | 381 |
| unfilled | 181 | 4,583 |

## Capacity

Over capacity is the capacity used above what's available. Only an unconstrained run can go over.

| resource | capacity | used | used % | peak day used | over capacity | dates over |
|---|---|---|---|---|---|---|
| MTB-BASE | 16,505 | 9,365 | 56.7% | 140 on 2028-02-28 | 0 | 0 |
| MTB-CARBON | 64,535 | 39,659 | 61.5% | 580 on 2028-02-28 | 0 | 0 |
| ROAD-BASE | 14,795 | 10,017 | 67.7% | 150 on 2027-02-08 | 0 | 0 |
| ROAD-CARBON | 27,315 | 20,102 | 73.6% | 230 on 2026-09-07 | 0 | 0 |

## Weeks of supply

WOS targets from `wos.csv` were turned into quantities using a first plan for demand only: a target's quantity is the units that leave its location in the `wos` weeks starting on its date. Those quantities were then planned like demand, as lines with `demand_id` **WOS**, and they use capacity. Each WOS line is the rise in the target since the last one. When a target falls, the stock above it is released for other demand. **Held** is WOS stock already at the location on the target date; WOS units built late only count once they arrive. The results above count real demand only. `wos_targets.csv` has every target.

![Weeks-of-supply targets](wos_targets.png)

| measure | value |
|---|---|
| Targets | 1,210 |
| WOS lines planned | 464 |
| WOS units | 19,371 |
| WOS units on time | 13,598 |
| WOS units late | 262 |
| WOS units unfilled | 5,511 |
| Units released by falling targets | 13,158 |

| item | location | targets | average target | average held | target held |
|---|---|---|---|---|---|
| RW-1378 | CMH-DC | 121 | 372 | 299 | 80.3% |
| RW-2984 | CMH-DC | 121 | 623 | 481 | 77.2% |
| RW-3980 | CMH-DC | 121 | 436 | 325 | 74.5% |
| RW-4418 | CMH-DC | 121 | 1,986 | 1,603 | 80.7% |
| RW-6416 | CMH-DC | 121 | 1,191 | 972 | 81.6% |
| RW-7298 | CMH-DC | 121 | 264 | 225 | 85.3% |
| RW-9304 | CMH-DC | 121 | 1,498 | 1,121 | 74.8% |
| RW-9324 | CMH-DC | 121 | 215 | 215 | 100.0% |
| RW-9835 | CMH-DC | 121 | 440 | 341 | 77.6% |
| RW-9901 | CMH-DC | 121 | 849 | 629 | 74.1% |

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
| `planned_shipments.csv` | Every shipment: lane, ship and arrival dates, units |
| `item_location_pegging.csv` | Which supply source each demand line's units came from |
| `capacity_utilization.csv` | Capacity used on each resource and day |
| `wos_targets.csv` | Each WOS target as a quantity, the WOS line planned for it, and stock held |
| `inventory_report.csv` | Projected stock for each item-location, week by week |
| `run_summary.csv` | The headline numbers in Results |
