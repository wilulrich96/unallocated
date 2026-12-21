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

The same inputs always give byte-for-byte identical outputs.

## Outputs

| file | one row per |
|---|---|
| `demand_fulfillment.csv` | Demand line: on-time, late and unfilled units, and a status |
| `planned_shipments.csv` | Shipment: item, lane, ship and arrival dates, and units. Demand lines sharing a lane and dates are combined. |
| `item_location_pegging.csv` | Units pegged from a supply source to a demand line, with the resource used, the route and shipment IDs |
| `capacity_utilization.csv` | Resource and day: capacity, capacity used, remaining and utilization. Only written when `capacity.csv` is given. |
| `run_summary.csv` | Overall metric, such as fill rate and units shipped |

## Running it

From the browser, click **Run Solver** on a project page.

From the command line, in the project folder:

```powershell
.\venv\Scripts\allocation-engine.exe run projects\two_stores_inventory
```

Add `--scenario NAME` to save under another name, or `--overwrite` to replace a
scenario's results without being asked.
