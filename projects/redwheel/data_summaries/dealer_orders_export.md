# dealer_orders_export.csv

Dealer (wholesale) orders: one row per order line.

| | |
|---|---|
| Rows | 2,472 (unique `Dealer Order #`) |
| Order dates | 2025-09-08 to 2026-09-06 |
| Dealers | 45 dealers in 20 states |
| Qty per order | 1–12 (median 6) |

**Columns:** `Dealer Order #`, `Dealer ID`, `Dealer Name`, `State`, `Order Date`, `Requested Ship Date`, `SKU`, `Class` (Road/MTB), `Size`, `Trim` (Base/Carbon), `Qty`, `Wholesale Price`, `Fulfilled (Y/N)`, `Shipped`. Dates are MM/DD/YYYY.

**Notes**
- 1,995 orders fulfilled and 477 open (2,878 units). 330 open orders have a requested ship date before 2026-09-07.
- Order to ship takes 7–29 days (median 18). Orders usually shipped about 3 days before the requested date.
- Wholesale prices are fixed per SKU at 72% of the DTC price.
- Column names and casing differ from the DTC file.
- 7 fulfilled orders have a `Shipped` date after the snapshot (latest 2026-10-01).

![Dealer weekly units](../charts/dealer_weekly_units_by_class.png)
