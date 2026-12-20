# Commercial_PO_Log.csv

Commercial and fleet purchase orders: one row per PO.

| | |
|---|---|
| Rows | 630 (unique `PO Number`) |
| PO dates | 2025-09-10 to 2026-09-06 |
| Accounts | 59 accounts; 6 types (tour operator, municipal, corporate, resort, university, rental fleet) |
| Units per PO | 1–37 (median 8) |

**Columns:** `PO Number`, `Account`, `Account Type`, `PO Date`, `Need By`, `Product` (SKU), `Class`, `Length` (= size), `Material` (= trim), `Units`, `Net Price`, `Fulfilled` (Yes/No), `Delivered`. Dates are DD-Mon-YYYY.

**Notes**
- 530 POs fulfilled and 100 open (917 units). 45 open POs are past their `Need By` date.
- PO to delivery takes 7–29 days (median 18), the same distribution as dealer orders. Deliveries arrived a median 23 days before `Need By`.
- Net price is fixed per SKU at 80% of the DTC price.
- There's no ship-to location.
- 2 fulfilled POs have a `Delivered` date after the snapshot.

![Commercial weekly units](../charts/commercial_weekly_units_by_class.png)
