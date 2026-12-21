# Scenario summary: base

Plan start **2024-05-01**. 2 demand lines for 3 units.

![Fill rate](run_summary.png)

## Results

| measure | value |
|---|---|
| Fill rate | 100.0% |
| On-time rate | 100.0% |
| Units on time | 3 |
| Units late | 0 |
| Units unfilled | 0 |
| Planned shipments | 1 |
| Units shipped (all lanes) | 2 |
| Capacity | constrained |
| Building late | allowed |

## Demand lines by status

A line is late if any of its units arrive late, so these units don't match the results above.

| status | lines | units |
|---|---|---|
| on time | 2 | 3 |

## Inputs used

| input | count |
|---|---|
| Demand lines | 2 |
| Item-locations with stock | 2 (3 units) |
| Genesis item-locations | 1 |
| Lanes | 3 |
| Capacity resources | none (production unlimited) |
| Capacity days | 0 |
| Item-locations made on a resource | 0 of 1 genesis |
| WOS targets | none |

## Output files

| file | what it holds |
|---|---|
| `demand_fulfillment.csv` | On-time, late and unfilled units for each demand line |
| `production_plan.csv` | The build plan: units made by location, resource, item and production end date |
| `planned_shipments.csv` | Every shipment: lane, ship and arrival dates, units |
| `item_location_pegging.csv` | Which supply source each demand line's units came from |
| `inventory_report.csv` | Projected stock for each item-location, week by week |
| `run_summary.csv` | The headline numbers in Results |
