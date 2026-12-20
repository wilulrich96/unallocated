# dtc_web_orders.csv

Direct-to-consumer web orders: one row per order.

| | |
|---|---|
| Rows | 10,872 (unique `order_id`) |
| Order dates | 2025-09-08 to 2026-09-06 |
| Grain | One order, always qty 1 |
| Customers / states | 9,985 customers, ship-to in 20 states |

**Columns:** `order_id`, `order_date` (YYYY-MM-DD), `customer_id`, `ship_to_state`, `sku`, `class` (road/mtb), `size` (S/M/L), `trim` (base/carbon), `qty`, `unit_price`, `is_fulfilled` (true/false), `ship_date`

**Notes**
- 8,736 orders fulfilled and 2,136 open. No open order has a `ship_date`, and the oldest open order is from 2026-05-05.
- Order to ship takes 2–10 days (median 6).
- One fixed price per SKU: road base $1,899, road carbon $3,999, MTB base $2,299, MTB carbon $4,899.
- Open orders are concentrated in carbon MTB (1,342 units). RW-9324 has none open.
- 3 fulfilled orders have a `ship_date` after the 2026-09-07 snapshot.
- There's no ship-from location.

![DTC weekly units](../charts/dtc_weekly_units_by_class.png)
