# Allocation engine: inputs and outputs

The engine reads `projects/<project>/solver_inputs/` and writes
`projects/<project>/solver_outputs/<scenario>/`. Inputs must match the format below
exactly. If anything is wrong the run stops, lists every problem, and writes nothing.

Rules for every file:

- **Column names:** must match exactly. They can be in any order. Unknown or repeated
  columns are errors.
- **Dates:** `YYYY-MM-DD` or `M/D/YYYY` (month first).
- **Quantities and days:** whole numbers.
- **Values:** spaces around values are trimmed, and fully blank lines are skipped.

## Required files

### settings.csv

| setting | value |
|---|---|
| plan_start_date | The first day anything can ship or be made. Stock on hand is available from this day. |

### demand.csv

| column | meaning |
|---|---|
| item | Item ID |
| location | Where the demand is |
| need_date | When it must arrive |
| demand_qty | Units, 1 or more |

Each line gets a `demand_id` from its line number: line 2 is `D0002`.

### item_location.csv

One line per item and location. A location that holds no stock and isn't a genesis
location can be left out.

| column | meaning |
|---|---|
| item | Item ID |
| location | Location ID |
| genesis | `TRUE` if the location can make new units of the item, otherwise `FALSE` |
| onhand_qty | Units on hand at the plan start. Blank means 0. |

## Optional files

### lanes.csv

Without this file, demand at each location can only use that location's own stock
and production, as in a single-factory plan.

| column | meaning |
|---|---|
| item | Item ID |
| from_location | Where units ship from |
| to_location | Where units ship to |
| lead_time_days | Days from ship to arrival, 0 or more |
| priority | *Optional.* Lower numbers are tried first. Blank or missing means 1. |


### capacity.csv and item_resource.csv

These two files limit production. Give both or neither. Without them, a genesis location
can make any amount on any day from the plan start.

`capacity.csv` says how much each resource (a production line, a machine, a crew) can
do each day:

| column | meaning |
|---|---|
| resource | Resource name |
| date | The day the capacity is available |
| capacity_qty | Capacity that day. Decimals are allowed, such as 7.5 hours. |

`item_resource.csv` says which resources can make each item, and how much capacity one
unit uses:

| column | meaning |
|---|---|
| item | Item ID |
| location | A genesis location for the item |
| resource | A resource in `capacity.csv` |
| usage_qty | Optional. Capacity one unit uses. Blank means 1. |
| priority | Optional whole number, 1 or more. Lower is tried first. Blank means 1. |

An item can have several resources. A genesis item-location with no rows here can make
any amount. Several items can share one resource: whichever demand line is planned first
uses the capacity first.

### wos.csv

Weeks-of-supply targets: how many weeks of outbound demand to hold as stock at a location.

| column | meaning |
|---|---|
| item | Item ID |
| location | A location listed for the item in `item_location.csv` |
| date | The date the target applies, such as the Monday of a week |
| wos | Whole weeks of supply to hold, 0 or more |

The solver plans these in two passes:

1. It turns each target into a quantity from **need dates**: the forward demand that
   needs to leave the location (or is needed there) in the `wos` weeks after the
   target's week, so from 7 days after the target date. A unit needs to leave a location
   on its need date less the lead times still ahead of it on its route. Routes come from
   a quick demand-only plan, run unconstrained. Demand already past due at the plan start
   isn't counted. It's backlog, and stock on hand is used for it first, so the target is
   net of backlog.
2. It plans again with those quantities as WOS lines (`demand_id` **WOS**), like demand:
   by date, after real demand due the same day, using stock, capacity and lanes. Each WOS
   line is the rise in the target since the last one. When a target falls, the stock
   held above it is released at the location (on the day it arrives, if it's late), and
   later demand can use it as `WOS stock`.

The results in `run_summary.csv` count real demand only, with separate `wos_*` metrics.
WOS lines can take capacity that later demand needed, so expect real demand's on-time
rate to fall.

## How demand is allocated

Demand lines are filled in order of need date, then item, location and line number.
For each line the engine looks for units in this order:

1. **Stock at the demand location.**
2. **New production,** if the location is a genesis location.
3. **Upstream lanes,** lowest `priority` first. Ties go to the shortest lead time, then
   `from_location`, then line number. Each upstream location is searched the same way:
   its stock, then its production, then its own lanes.

Units are planned to arrive just in time. Units that can't be ready in time still ship
as early as possible, and the demand is marked late. Demand with no supply left is
unfilled.

Production on resources tries every resource, in priority order, on days that are still
on time (latest day first). Only then does it use late days (earliest first), again in
priority order. Ties in priority go to the resource name. Only whole units are made, so
a day with 1.5 capacity left and a usage of 1 makes 1 unit.

### Building late

By default, when there isn't enough capacity by the need date, a constrained run builds
after it and marks the demand late. Untick **Allow building late** on the Run Solver page,
or pass `--no-build-late`, to use only capacity on or before each need date. Demand that
can't be built in time is then unfilled, which shows the real shortages. Past-due demand
can't be built on time at all, so it's unfilled unless stock covers it. Unlimited
production (no `item_resource.csv` row) isn't affected, and unconstrained runs ignore this
option. `run_summary.csv` records it as `build_late`.

### Unconstrained runs

Tick **Unconstrained** on the Run Solver page, or pass `--unconstrained` on the command
line, to see what the plan needs when capacity doesn't hold anything back. Production on
a resource is then made just in time, like unlimited production, and the capacity it uses
is booked to the item's top-priority resource, on the latest capacity date on or before
the production day. Used capacity can go over what's available: `over_qty` in
`capacity_utilization.csv` shows by how much. The run summary marks the run as
unconstrained, and `run_summary.csv` has `capacity_mode` and `capacity_over_qty`.

The same inputs always give byte-for-byte identical outputs.

## Outputs

| file | one row per |
|---|---|
| `demand_fulfillment.csv` | Demand line: on-time, late and unfilled units, and a status |
| `production_plan.csv` | The build plan. Location, resource, item and production end date (the date the units are finished: the capacity date used, or the just-in-time date for unlimited production, which has no resource), with units built, split into `demand_qty` and `wos_qty`. |
| `planned_shipments.csv` | Shipment: item, lane, ship and arrival dates, and units. Demand lines sharing a lane and dates are combined. |
| `item_location_pegging.csv` | Units pegged from a supply source to a demand line, with the resource used, the route and shipment IDs |
| `capacity_utilization.csv` | Resource and day: capacity, capacity used, remaining, over capacity (unconstrained runs) and utilization. Only written when `capacity.csv` is given. |
| `wos_targets.csv` | Each WOS target: its quantity, the WOS line planned, units released, and stock held (`held_qty` only counts units that have arrived). Only written when `wos.csv` is given. |
| `inventory_report.csv` | Item-location and week (weeks start on the plan start date): opening stock, produced, received, shipped, consumed by demand there, closing stock, and the week's WOS target if there is one. Covers every row of `item_location.csv`. WOS units stay in stock, because they're held, not used. On the web page, pick an item-location to chart its stock. |
| `run_summary.csv` | Overall metric, such as fill rate and units shipped |

## Running it

From the browser, click **Run Solver** on a project page.

From the command line, in the project folder:

```powershell
.\venv\Scripts\allocation-engine.exe run projects\two_stores_inventory
```

Add `--scenario NAME` to save under another name, or `--overwrite` to replace a
scenario's results without being asked.
