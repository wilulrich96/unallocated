# Scenario summary: base2

Plan start **2026-09-07**. 3,886 demand lines for 85,553 units.

![Fill rate](run_summary.png)

## Results

| measure | value |
|---|---|
| Fill rate | 100.0% |
| On-time rate | 88.6% |
| Units on time | 75,778 |
| Units late | 9,775 |
| Units unfilled | 0 |
| Planned shipments | 4,769 |
| Units shipped (all lanes) | 170,071 |

## Demand lines by status

A line is late if any of its units arrive late, so these units don't match the results above.

| status | lines | units |
|---|---|---|
| on time | 3,385 | 75,618 |
| late | 501 | 9,935 |

## Inputs used

| input | count |
|---|---|
| Demand lines | 3,886 |
| Item-locations with stock | 17 (3,000 units) |
| Genesis item-locations | 10 |
| Lanes | 40 |
| Capacity days | 1,210 |

## Output files

| file | what it holds |
|---|---|
| `demand_fulfillment.csv` | On-time, late and unfilled units for each demand line |
| `planned_shipments.csv` | Every shipment: lane, ship and arrival dates, units |
| `item_location_pegging.csv` | Which supply source each demand line's units came from |
| `capacity_utilization.csv` | Production at each genesis location against its capacity |
| `run_summary.csv` | The headline numbers in Results |
