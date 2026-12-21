# Scenario summary: base

Plan start **2026-09-07**. 3,886 demand lines for 85,553 units.

![Fill rate](run_summary.png)

## Results

| measure | value |
|---|---|
| Fill rate | 100.0% |
| On-time rate | 89.2% |
| Units on time | 76,311 |
| Units late | 9,242 |
| Units unfilled | 0 |
| Planned shipments | 4,762 |
| Units shipped (all lanes) | 170,071 |

## Demand lines by status

A line is late if any of its units arrive late, so these units don't match the results above.

| status | lines | units |
|---|---|---|
| on time | 3,406 | 76,263 |
| late | 480 | 9,290 |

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

## Output files

| file | what it holds |
|---|---|
| `demand_fulfillment.csv` | On-time, late and unfilled units for each demand line |
| `planned_shipments.csv` | Every shipment: lane, ship and arrival dates, units |
| `item_location_pegging.csv` | Which supply source each demand line's units came from |
| `capacity_utilization.csv` | Capacity used on each resource and day |
| `run_summary.csv` | The headline numbers in Results |
