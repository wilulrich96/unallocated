# plant_inventory_snapshot.csv

Redwheel's own on-hand finished goods.

| | |
|---|---|
| Rows | 20 (10 SKUs × 2 locations) |
| As of | 2026-09-07 (single date) |
| Locations | `RENO-FG` Reno Plant – Finished Goods; `CMH-DC` Columbus Distribution Center |
| Total on hand | 3,000 units (Reno 1,965, Columbus 1,035) |

**Columns:** `as_of_date`, `location_code`, `location_name`, `sku`, `on_hand_qty`

**Notes**
- RW-9324 (MTB base M) is 1,900 of the 3,000 units.
- The carbon MTB SKUs have 10–25 units each, all at Reno, with none at Columbus.
- No file links Reno to Columbus. That Reno is the plant feeding the DC is an inference from the names.
