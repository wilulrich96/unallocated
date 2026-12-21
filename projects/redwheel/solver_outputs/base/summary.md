# Scenario summary: base

Plan start **2026-09-07**. 3,886 demand lines for 85,553 units.

![Fill rate](run_summary.png)

## Results

| measure | value |
|---|---|
| Fill rate | 100.0% |
| On-time rate | 74.7% |
| Units on time | 63,869 |
| Units late | 21,684 |
| Units unfilled | 0 |
| Planned shipments | 4,518 |
| Units shipped (all lanes) | 171,478 |
| Capacity | constrained |
| Building late | allowed |

## Demand lines by status

A line is late if any of its units arrive late, so these units don't match the results above.

| status | lines | units |
|---|---|---|
| on time | 2,980 | 62,228 |
| late | 906 | 23,325 |

## Capacity

Over capacity is the capacity used above what's available. Only an unconstrained run can go over.

| resource | capacity | used | used % | peak day used | over capacity | dates over |
|---|---|---|---|---|---|---|
| MTB-BASE | 16,505 | 9,971 | 60.4% | 140 on 2028-02-28 | 0 | 0 |
| MTB-CARBON | 64,535 | 42,926 | 66.5% | 580 on 2027-09-06 | 0 | 0 |
| ROAD-BASE | 14,795 | 10,017 | 67.7% | 150 on 2026-09-07 | 0 | 0 |
| ROAD-CARBON | 27,315 | 21,046 | 77.0% | 230 on 2026-09-07 | 0 | 0 |

## Weeks of supply

WOS targets from `wos.csv` were turned into quantities using a first plan for demand only: a target's quantity is the units that leave its location in the `wos` weeks starting on its date. Those quantities were then planned like demand, as lines with `demand_id` **WOS**, and they use capacity. Each WOS line is the rise in the target since the last one. When a target falls, the stock above it is released for other demand. **Held** is WOS stock already at the location on the target date; WOS units built late only count once they arrive. The results above count real demand only. `wos_targets.csv` has every target.

![Weeks-of-supply targets](wos_targets.png)

| measure | value |
|---|---|
| Targets | 1,210 |
| WOS lines planned | 421 |
| WOS units | 22,231 |
| WOS units on time | 9,174 |
| WOS units late | 13,057 |
| WOS units unfilled | 0 |
| Units released by falling targets | 21,529 |

| item | location | targets | average target | average held | target held |
|---|---|---|---|---|---|
| RW-1378 | CMH-DC | 121 | 375 | 356 | 95.1% |
| RW-2984 | CMH-DC | 121 | 629 | 583 | 92.6% |
| RW-3980 | CMH-DC | 121 | 454 | 393 | 86.6% |
| RW-4418 | CMH-DC | 121 | 2,083 | 1,827 | 87.7% |
| RW-6416 | CMH-DC | 121 | 1,249 | 1,076 | 86.1% |
| RW-7298 | CMH-DC | 121 | 264 | 259 | 98.2% |
| RW-9304 | CMH-DC | 121 | 1,600 | 1,293 | 80.8% |
| RW-9324 | CMH-DC | 121 | 215 | 215 | 100.0% |
| RW-9835 | CMH-DC | 121 | 440 | 418 | 95.0% |
| RW-9901 | CMH-DC | 121 | 882 | 775 | 87.9% |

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
