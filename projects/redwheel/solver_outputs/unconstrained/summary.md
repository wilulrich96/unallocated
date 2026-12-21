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
| Planned shipments | 4,705 |
| Units shipped (all lanes) | 170,776 |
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
| MTB-BASE | 16,505 | 9,885 | 59.9% | 1,374 on 2026-09-07 | 1,244 | 1 |
| MTB-CARBON | 64,535 | 42,492 | 65.8% | 6,024 on 2026-09-07 | 5,649 | 1 |
| ROAD-BASE | 14,795 | 9,967 | 67.4% | 754 on 2026-09-07 | 762 | 2 |
| ROAD-CARBON | 27,315 | 20,914 | 76.6% | 1,968 on 2026-09-07 | 3,343 | 6 |

## Weeks of supply

WOS targets from `wos.csv` were turned into quantities from need dates: a target's quantity is the forward demand that needs to leave its location in the `wos` weeks after the target's week (need date less the lead times still ahead). Demand already past due at the plan start isn't counted, because stock on hand goes to that backlog first, so targets are net of backlog. Those quantities were then planned like demand, as lines with `demand_id` **WOS**, and they use capacity. Each WOS line is the rise in the target since the last one. When a target falls, the stock above it is released for other demand. **Held** is WOS stock already at the location on the target date; WOS units built late only count once they arrive. The results above count real demand only. `wos_targets.csv` has every target.

![Weeks-of-supply targets](wos_targets.png)

| measure | value |
|---|---|
| Targets | 1,210 |
| WOS lines planned | 454 |
| WOS units | 18,760 |
| WOS units on time | 13,439 |
| WOS units late | 5,321 |
| WOS units unfilled | 0 |
| Units released by falling targets | 18,760 |

| item | location | targets | average target | average held | target held |
|---|---|---|---|---|---|
| RW-1378 | CMH-DC | 121 | 368 | 365 | 99.4% |
| RW-2984 | CMH-DC | 121 | 615 | 611 | 99.3% |
| RW-3980 | CMH-DC | 121 | 431 | 427 | 99.1% |
| RW-4418 | CMH-DC | 121 | 1,978 | 1,970 | 99.6% |
| RW-6416 | CMH-DC | 121 | 1,187 | 1,182 | 99.6% |
| RW-7298 | CMH-DC | 121 | 260 | 257 | 99.0% |
| RW-9304 | CMH-DC | 121 | 1,490 | 1,482 | 99.5% |
| RW-9324 | CMH-DC | 121 | 214 | 214 | 100.0% |
| RW-9835 | CMH-DC | 121 | 432 | 428 | 99.0% |
| RW-9901 | CMH-DC | 121 | 842 | 837 | 99.3% |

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
