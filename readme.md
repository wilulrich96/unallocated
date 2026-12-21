# Unallocated
- Building out a interactive platform for demand supply match and allocation
- Unallocated helps users make better allocation decsiisons and find hidden gaps and innefficiences in their supply chain

# Purpose
- user friendly web application that takes supply chain demand data and builds out network

# Tech
- flask for web app
- python pip for env handling 

## UI:
- home page... select new or existing project
- group into projects (redwheel is one project)
	for each project:
		- home page with map of the supply chain network
		- raw data pages: grouped into orders, inventory, capacity plan and sales forecast
		- have links to cleansed demand (orders + sales forecast), inventory, capacity plan
		- have scenarios pages that shows output of each model that's been run

# Solver
The allocation engine (`src/allocation_engine`) reads `projects/<project>/solver_inputs/` and saves results to `projects/<project>/solver_outputs/<scenario>/`. Full format rules are in [docs/solver_inputs.md](docs/solver_inputs.md).

## Inputs
Column names must match exactly. Dates are `YYYY-MM-DD` or `M/D/YYYY`, and quantities are whole numbers. If anything is wrong, the run lists every problem and saves nothing.

| file | required | columns | what it holds |
|---|---|---|---|
| `settings.csv` | yes | `setting`, `value` | `plan_start_date`: the first day anything can ship or be made |
| `demand.csv` | yes | `item`, `location`, `need_date`, `demand_qty` | What's needed, where and by when |
| `item_location.csv` | yes | `item`, `location`, `genesis`, `onhand_qty` | Stock on hand, and whether a location can make the item (`genesis` TRUE/FALSE) |
| `lanes.csv` | no | `item`, `from_location`, `to_location`, `lead_time_days`, optional `priority` | Which locations ship to each other. Lower `priority` is tried first. Leave it out for a single-location plan. |
| `capacity.csv` | no | `resource`, `date`, `capacity_qty` | Capacity of each resource (such as a production line) each day. Without it, production is unlimited. |
| `wos.csv` | no | `item`, `location`, `date`, `wos` | Weeks-of-supply targets. Converted to quantities from forward demand by need date (net of backlog), then planned as `WOS` demand lines. |
| `item_resource.csv` | with `capacity.csv` | `item`, `location`, `resource`, optional `usage_qty` and `priority` | Which resources make each item, and how much capacity one unit uses (blank means 1). |

## How it allocates
- Demand is filled by need date, then item, location and line number.
- For each demand line: stock at the location first, then production if it's a genesis location, then upstream lanes in priority order.
- **Allow building late** (on by default; `--no-build-late` turns it off) applies to constrained runs. Off means production only uses capacity on or before the need date, so demand that can't be met in time is unfilled instead of late.
- An **unconstrained** run (a checkbox on Run Solver, or `--unconstrained`) still books capacity use but never lets it limit production, so `over_qty` in `capacity_utilization.csv` shows how much more capacity the plan needs.
- Production on resources uses on-time capacity on every resource (in priority order) before any late capacity. Items sharing a resource take capacity in the order their demand is planned.
- Units arrive just in time where possible. Late units still ship and are marked late; demand with no supply is marked unfilled.
- The same inputs always give identical outputs.

## Outputs
| file | one row per |
|---|---|
| `demand_fulfillment.csv` | Demand line: on-time, late and unfilled units, and a status |
| `production_plan.csv` | The build plan: location, resource, item, production end date and units, split into demand and WOS units |
| `planned_shipments.csv` | Shipment: item, lane, ship and arrival dates, and units |
| `item_location_pegging.csv` | Units pegged from a supply source to a demand line, with the route taken |
| `capacity_utilization.csv` | Resource and day: capacity, capacity used, over capacity and utilization. Only written when `capacity.csv` is given. |
| `wos_targets.csv` | WOS target: quantity, WOS line planned, units released and stock held. Only written when `wos.csv` is given. |
| `inventory_report.csv` | Item-location and week: opening, produced, received, shipped, consumed and closing stock, plus the WOS target. The web page has an item-location picker that charts stock over the plan. |
| `run_summary.csv` | Overall metric, such as fill rate and units shipped |

## Running it
- **Browser:** click **Run Solver** on a project page.
- **Command line:** `.\venv\Scripts\allocation-engine.exe run projects\two_stores_inventory`
  - `--scenario NAME` saves the results under another name.
  - `--overwrite` replaces existing results without asking.
- Both ask before overwriting a scenario that already has results.
