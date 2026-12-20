# forecast_dealer.csv

Weekly dealer sales forecast by SKU.

| | |
|---|---|
| Rows | 1,560 (156 weeks × 10 SKUs) |
| Weeks | 2026-09-07 to 2029-08-27, every Monday |
| Grain | Week × SKU (no size/class/trim columns) |

**Columns:** `week_start`, `sku`, `forecast_units`

**Notes**
- No duplicates, zeros or negatives.
- Total 56,301 units (min 5 a week per SKU), the largest channel. The next 52 weeks are +2% on the last 52 weeks of dealer orders.
- The same schema is used for all three forecast files.
- Demand is seasonal: highest in Mar–May, lowest in Sep–Nov.
- Road carbon spikes for 3 weeks (2027-07-05 to 07-19) in all three channels.
- The forecasts run 8 months past the end of the capacity plan.
- SKU attributes come from the order files (each SKU has one class, size and trim).

![Forecast by channel](../charts/forecast_weekly_by_channel.png)
