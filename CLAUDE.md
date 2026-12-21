# unAllocated

Atomic SWE case study (brief: `C:\Users\willu\Documents\atomic_case_study\Redwheel Case Study.docx`). RedWheel, a fictional bike maker, needs a weekly build plan through 2028 that hits weeks-of-supply (WOS) targets within capacity. Deliverables: master data, a one-button allocation engine, a UI to present to clients, and a summary doc (`docs/case_study_summary.md`). The user knows Python well and wants speed. They commit their own work, so don't commit unless asked.

## Layout and commands

- `app.py`: the Flask UI, with Bootstrap and a soft white, grey and black style. Routes: project pages by section (`raw`, `solver_inputs`, `solver_outputs`), markdown pages (project-root `*.md`, and each scenario's `summary.md`), Run Solver, and the inventory chart (drawn on request).
- `src/allocation_engine/`: the installable engine (`pip install -e .`). Modules: `inputs.py` (strict validation), `solver.py`, `outputs.py` (tables and `summary.md`), `charts.py` (matplotlib PNGs), `engine.py` (`run_project`), `cli.py`.
- `transforms/redwheel.py`: turns `projects/redwheel/raw` into `solver_inputs/` and `transformation_summary.md`. Stdlib only, and running it twice gives identical files.
- `projects/<name>/`: `raw/`, `solver_inputs/`, `solver_outputs/<scenario>/`, and optional `data_summaries/`.
- `docs/solver_inputs.md` is the format spec. The readme also has a Solver section. Update both when inputs or outputs change.
- **Run:** use the venv `.\venv\Scripts\python.exe`.
  - Tests: `python -m unittest discover tests`
  - Solver: `allocation-engine run projects/redwheel [--scenario NAME] [--overwrite] [--unconstrained] [--no-build-late]`
  - App: preview config `unallocated` in `.claude/launch.json`, port 5000. Restart it after changing `app.py`.
- **Windows:** keep `readme.md` CRLF. When editing a file, keep its line endings and check that each replace matches exactly once.

## Solver rules (greedy, deterministic)

- Lines are planned by need date. For each line: stock at the location, then released WOS stock, then production (genesis), then upstream lanes by `priority`.
- **Capacity:** `capacity.csv` (resource, date, qty) plus `item_resource.csv` (item, location, resource, optional `usage_qty` and `priority`). Give both files or neither. Without them, production is unlimited and just in time.
  - Production uses on-time days on every resource before any late day.
  - SKUs sharing a resource are served first come, first served.
- **Run options:**
  - `unconstrained` books capacity use without limiting it, and reports `over_qty`.
  - `allow_late=False` stops building after the need date, so shortfalls show as unfilled. Constrained runs only.
- **WOS (`wos.csv`: item, location, date, wos)** is planned in two passes:
  1. A demand-only plan, run unconstrained, gives each unit's route.
  2. Each target becomes the forward demand that needs to leave the location in the N weeks after the target's week (need date less the lead time still ahead). Past-due demand is excluded, so targets are net of backlog. Targets are planned as `demand_id` **WOS** lines, each the rise in the target since the last one. A falling target releases held stock as dated lots.
- **Outputs:** `demand_fulfillment`, `planned_shipments`, `item_location_pegging`, `capacity_utilization` (only with capacity inputs), `production_plan` (the build plan), `inventory_report` (weekly stock per item-location), `wos_targets` (only with `wos.csv`), `run_summary` and `summary.md`, each CSV with a PNG beside it.
  - Real-demand metrics leave WOS lines out.

## RedWheel assumptions (in `transformation_summary.md`)

- **Network:** RENO-FG (makes every SKU) → CMH-DC, 7 days (assumed) → CUST-DTC, CUST-DEALER and CUST-COMMERCIAL, 0 days.
- **Demand:** open orders only.
  - Need date: DTC order date, dealer requested ship date, commercial need-by date.
  - Forecast is added on top and cut after 2028-12-25, the end of the capacity plan.
  - Grouped into Monday weeks. Plan start is 2026-09-07.
- **Supply:** the plant and DC snapshot. Dealer stock is excluded.
- **Capacity:** each line (class × trim) is a resource, at one unit per bike.
- **WOS targets:** at CMH-DC per SKU. Road 8 weeks (10 from 2028), base MTB 12, carbon MTB 15.

## Open gaps against the brief

1. **WOS isn't reported in weeks:** there's no projected WOS per SKU per week against the target, no starting WOS net of backlog, and no "hits target" KPI. The brief asks for KPIs that confirm the targets.
2. **No consolidated master data layer (Part 1):** the transform goes straight to engine inputs. The idea is a `master/` folder with orders (all channels, fulfilled orders flagged), inventory (including dealer stock, flagged), capacity and forecast.
3. **Two steps, not one button:** Run Solver doesn't run the transform first.
4. **Real demand vs WOS:** in `base`, WOS lines take capacity ahead of later demand, and real demand on time is 71.3%. Planning real demand before WOS would be a run option to try.
