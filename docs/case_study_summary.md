# unAllocated: RedWheel case study summary

## About this project

RedWheel makes bikes at one plant in Reno and ships them through a DC in Columbus to three channels: direct to consumer, dealers and commercial. The brief asked for a weekly build plan that meets demand and hits weeks-of-supply (WOS) targets within line capacity.

unAllocated is a Flask web app with an allocation engine behind it. Raw files are turned into exact solver inputs by `transforms/redwheel.py`. The engine runs from the **Run Solver** button or the `allocation-engine` command, and every output comes with a chart and a summary page.

## Assumptions

- **Network:** Reno (makes every SKU) → Columbus DC (7 days, assumed) → one customer node per channel (0 days).
- **Demand:** open orders only, plus forecast through 2028-12-25, the end of the capacity plan. Need date: order date for DTC, requested ship date for dealers, need-by date for commercial.
- **Supply:** the plant and DC inventory snapshot as of 2026-09-07. Dealer stock is excluded, because it's already sold.
- **Capacity:** each line (class × trim) is a resource. SKUs on a line share its weekly capacity, one unit per bike.
- **WOS targets:** held at the DC, per SKU: road 8 weeks (10 from 2028), base MTB 12, carbon MTB 15.
- **Past-due orders** keep their original week, so they plan as late.

The full list, with the numbers that tie back to the raw data, is in the project's Transformation summary page.

## What this allocation engine does

- **Plans one line at a time, by need date.** For each line it uses stock first, then production, then upstream lanes in priority order. The same inputs always give identical outputs.
- **Respects capacity by resource,** with usage rates and resource priorities. It pre-builds when it can and builds late when it must.
- **Plans WOS targets:** it converts weeks into units from forward demand by need date, net of backlog, then plans those units as `WOS` lines that use capacity.
- **Run options:**
  - *Unconstrained* shows how much capacity the plan really needs.
  - *No building late* turns shortfalls into unfilled demand.
- **Reports** the weekly build plan (`production_plan.csv`), demand fulfillment, shipments, pegging, capacity use, WOS targets and weekly inventory.

| RedWheel scenario | On time | Late units | Unfilled units | Capacity over |
|---|---|---|---|---|
| `base` | 71.3% | 24,570 | 0 | 0 |
| `unconstrained` | 93.9% | 5,243 | 0 | 10,998 |
| `no_late_builds` | 93.5% | 816 | 4,709 | 0 |

These percentages and units are for real demand only, so WOS lines are left out. In `base`, building WOS stock takes capacity that later orders needed. The extra capacity needed falls mostly in the first week, for past-due carbon MTB orders, and in the July 2027 road carbon peak.

## What this allocation engine doesn't do

- **Optimization:** it's a greedy, rules-based planner. It doesn't search for the best plan, such as trading one late order for another or levelling production.
- **Revenue or cost analysis:** it plans units only, with no prices, margins, costs or service-level value.
- **Recommend parameters:** it doesn't suggest WOS targets, lane priorities, capacity changes or build strategies. It shows the effect of the ones you give it.
- **Orders ahead of forecast:** it ranks demand by date, not by type or channel.

## Final thoughts

- I enjoyed the exercise. It's a real planning problem with messy data, competing goals and judgement calls on every assumption.
- I saw the power of AI to quickly build a working solver, along with the web app, the data transformation, the tests and the docs around it. My time went on the planning decisions instead of the plumbing.
