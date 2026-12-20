# dealer_stock_report.csv

Dealer-reported on-hand stock.

| | |
|---|---|
| Rows | 356 (unique dealer × item) |
| Count dates | 2026-09-02 to 2026-09-07 (varies by row) |
| Dealers | 45 in 20 states, the same 45 IDs as the dealer orders file |
| Total on hand | 2,000 units |

**Columns:** `Dealer #`, `Dealer`, `State`, `Item` (SKU), `On Hand`, `Count Date` (MM/DD/YYYY)

**Notes**
- Dealers report 4–10 of the 10 SKUs. A missing row could mean zero stock or simply not reported.
- It isn't one snapshot: counts are spread over 6 days.
- This stock has already been sold to dealers. Whether it counts toward Redwheel's supply is an open question.
