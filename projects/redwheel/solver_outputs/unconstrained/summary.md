# Scenario summary: unconstrained

Plan start **2026-09-07**. 3,886 demand lines for 85,553 units.

> **Unconstrained run.** Capacity didn't limit production. Every item was made just
> in time, and the capacity it used was booked to its top-priority resource. Used
> capacity can go over what's available, so this run shows how much capacity the
> plan really needs. Late units here come from lead times and stock, not capacity.

![Fill rate](run_summary.png)

## Results

| measure | value |
|---|---|
| Fill rate | 100.0% |
| On-time rate | 93.9% |
| Units on time | 80,310 |
| Units late | 5,243 |
| Units unfilled | 0 |
| Planned shipments | 4,641 |
| Units shipped (all lanes) | 171,478 |
| Capacity | unconstrained (recorded, not limiting) |
| Building late | n/a (unconstrained) |

## Demand lines by status

A line is late if any of its units arrive late, so these units don't match the results above.

| status | lines | units |
|---|---|---|
| on time | 3,661 | 80,296 |
| late | 225 | 5,257 |

## Capacity

Over capacity is how much more each resource would need to make the plan without anything being late for capacity.

| resource | capacity | used | used % | peak day used | over capacity | dates over |
|---|---|---|---|---|---|---|
| MTB-BASE | 16,505 | 9,971 | 60.4% | 2,004 on 2026-09-07 | 1,890 | 4 |
| MTB-CARBON | 64,535 | 42,926 | 66.5% | 9,341 on 2026-09-07 | 9,090 | 3 |
| ROAD-BASE | 14,795 | 10,017 | 67.7% | 993 on 2026-09-07 | 1,028 | 4 |
| ROAD-CARBON | 27,315 | 21,046 | 77.0% | 2,824 on 2026-09-07 | 4,591 | 9 |

## Weeks of supply

WOS targets from `wos.csv` were turned into quantities using a first plan for demand only: a target's quantity is the units that leave its location in the `wos` weeks starting on its date. Those quantities were then planned like demand, as lines with `demand_id` **WOS**, and they use capacity. Each WOS line is the rise in the target since the last one. When a target falls, the stock above it is released for other demand. **Held** is WOS stock already at the location on the target date; WOS units built late only count once they arrive. The results above count real demand only. `wos_targets.csv` has every target.

![Weeks-of-supply targets](wos_targets.png)

| measure | value |
|---|---|
| Targets | 1,210 |
| WOS lines planned | 464 |
| WOS units | 23,798 |
| WOS units on time | 13,645 |
| WOS units late | 10,153 |
| WOS units unfilled | 0 |
| Units released by falling targets | 23,096 |

| item | location | targets | average target | average held | target held |
|---|---|---|---|---|---|
| RW-1378 | CMH-DC | 121 | 372 | 369 | 99.2% |
| RW-2984 | CMH-DC | 121 | 623 | 617 | 99.1% |
| RW-3980 | CMH-DC | 121 | 445 | 436 | 98.1% |
| RW-4418 | CMH-DC | 121 | 2,006 | 1,989 | 99.1% |
| RW-6416 | CMH-DC | 121 | 1,203 | 1,193 | 99.1% |
| RW-7298 | CMH-DC | 121 | 264 | 261 | 98.7% |
| RW-9304 | CMH-DC | 121 | 1,520 | 1,501 | 98.8% |
| RW-9324 | CMH-DC | 121 | 215 | 215 | 100.0% |
| RW-9835 | CMH-DC | 121 | 440 | 434 | 98.7% |
| RW-9901 | CMH-DC | 121 | 859 | 848 | 98.7% |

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
