"""Turn a solved plan into the output tables.

Every table is sorted on fixed keys and dates are written as YYYY-MM-DD, so the same
plan always produces byte-for-byte identical files.
"""

import csv
from datetime import timedelta
from decimal import Decimal

from .solver import WOS_ID


def _iso(day):
    return day.isoformat() if day else ""


def _qty(value):
    """A capacity amount without float noise: 12, 0.5, 7.25."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _qty_text(value):
    """_qty with thousands separators, for the summary page: 16,505 or 1,234.5."""
    whole, _, frac = _qty(value).partition(".")
    sign = "-" if whole.startswith("-") else ""
    text = f"{sign}{int(whole.lstrip('-')):,}"
    return f"{text}.{frac}" if frac else text


def _days_late(arrival, need):
    return max(0, (arrival - need).days)


INVENTORY_COLUMNS = ["item", "location", "week_start", "opening_qty", "produced_qty", "received_qty",
                     "shipped_qty", "consumed_qty", "closing_qty", "wos_target_qty"]


def _inventory_rows(result):
    """Projected stock for every item-location in item_location.csv, one row per week.

    Weeks start on the plan start date. Stock goes up with production and arrivals, and
    down with shipments out and demand met at the location (on its need date, or on
    arrival if late). Units delivered for a
    WOS line stay in stock, because they're held, not used.
    """
    inputs = result.inputs
    start = inputs.plan_start_date
    flows = {}  # (item, location) -> {week index: [produced, received, shipped, consumed]}
    last_day = start

    def add(item, location, day, column, qty):
        nonlocal last_day
        if (item, location) in inputs.item_locations:
            week = (day - start).days // 7
            flows.setdefault((item, location), {}).setdefault(week, [0, 0, 0, 0])[column] += qty
        last_day = max(last_day, day)

    for line_key, d in result.lines:
        last_day = max(last_day, d.need_date)
        for piece in result.pieces[line_key]:
            if piece.supply_type == "production":
                add(d.item, piece.supply_location, piece.supply_date, 0, piece.qty)
            for hop in piece.hops:
                add(d.item, hop.from_location, hop.ship_date, 2, piece.qty)
                add(d.item, hop.to_location, hop.arrival_date, 1, piece.qty)
            if d.demand_id != WOS_ID:  # used on its need date, or when it arrives if late
                add(d.item, d.location, max(piece.ready_date, d.need_date), 3, piece.qty)

    targets = {}  # (item, location, week) -> target qty (the week's last target)
    for plan in result.wos:
        t = plan.target
        targets[(t.item, t.location, (t.date - start).days // 7)] = t.target_qty

    weeks = (last_day - start).days // 7 + 1
    rows = []
    for item, location in sorted(inputs.item_locations):
        stock = inputs.onhand.get((item, location), 0)
        for week in range(weeks):
            produced, received, shipped, consumed = flows.get((item, location), {}).get(week, [0, 0, 0, 0])
            closing = stock + produced + received - shipped - consumed
            target = targets.get((item, location, week), "")
            rows.append([item, location, _iso(start + timedelta(weeks=week)), stock, produced, received,
                         shipped, consumed, closing, target])
            stock = closing
    return rows


def _production_rows(result):
    """The build plan: units made at each location, on each resource, for each item and date.

    The date is when the units are finished: the capacity date they used, or the
    just-in-time date for unlimited production (no resource). Split into units for demand
    and units for WOS lines.
    """
    made = {}  # (location, resource, item, date) -> [demand units, WOS units]
    for line_key, d in result.lines:
        for piece in result.pieces[line_key]:
            if piece.supply_type == "production":
                key = (piece.supply_location, piece.resource, d.item, piece.supply_date)
                made.setdefault(key, [0, 0])[1 if d.demand_id == WOS_ID else 0] += piece.qty
    return [
        [location, resource, item, _iso(day), demand_qty + wos_qty, demand_qty, wos_qty]
        for (location, resource, item, day), (demand_qty, wos_qty) in sorted(made.items())
    ]


def build_tables(result):
    """Return {file name: (header, rows)} for every output file."""
    inputs = result.inputs
    # Every line in planning order: real demand, and WOS lines (demand_id "WOS")
    lines = result.lines
    demand = [d for _, d in lines if d.demand_id != WOS_ID]

    # Planned shipments: every hop of every piece, combined when they share a lane and dates
    shipments = {}
    for line_key, d in lines:
        for piece in result.pieces[line_key]:
            for hop in piece.hops:
                key = (hop.ship_date, d.item, hop.from_location, hop.to_location, hop.arrival_date)
                shipments.setdefault(key, [hop.lead_time_days, 0])[1] += piece.qty
    shipment_ids = {key: f"S{n:04d}" for n, key in enumerate(sorted(shipments), start=1)}
    shipment_rows = [
        [shipment_ids[key], key[1], key[2], key[3], _iso(key[0]), _iso(key[4]), lead, qty]
        for key, (lead, qty) in sorted(shipments.items())
    ]

    # Pegging and fulfilment
    pegging_rows, fulfilment_rows = [], []
    totals = {"on_time": 0, "late": 0, "unfilled": 0}
    wos_totals = {"lines": 0, "units": 0, "on_time": 0, "late": 0, "unfilled": 0}
    for line_key, d in lines:
        on_time = late = 0
        last_arrival, worst = None, 0
        for piece in result.pieces[line_key]:
            arrival = piece.ready_date
            lateness = _days_late(arrival, d.need_date)
            route = " > ".join([h.from_location for h in piece.hops] + [d.location])
            ids = ";".join(
                shipment_ids[(h.ship_date, d.item, h.from_location, h.to_location, h.arrival_date)]
                for h in piece.hops
            )
            pegging_rows.append([
                d.demand_id, d.item, d.location, _iso(d.need_date), piece.qty,
                piece.supply_location, piece.supply_type, piece.resource, _iso(piece.supply_date),
                route, ids, _iso(arrival), lateness,
            ])
            if lateness:
                late += piece.qty
            else:
                on_time += piece.qty
            last_arrival = max(last_arrival, arrival) if last_arrival else arrival
            worst = max(worst, lateness)

        unfilled = d.qty - on_time - late
        if unfilled == d.qty:
            status = "unfilled"
        elif unfilled:
            status = "partly filled"
        elif late:
            status = "late"
        else:
            status = "on time"
        fulfilment_rows.append([
            d.demand_id, d.item, d.location, _iso(d.need_date), d.qty,
            on_time, late, unfilled, _iso(last_arrival), worst, status,
        ])
        counts = wos_totals if d.demand_id == WOS_ID else totals
        counts["on_time"] += on_time
        counts["late"] += late
        counts["unfilled"] += unfilled
        if d.demand_id == WOS_ID:
            wos_totals["lines"] += 1
            wos_totals["units"] += d.qty

    # Capacity utilisation for every resource and day in capacity.csv. An unconstrained run
    # can use more than the capacity (over_qty), or book a day with no capacity listed.
    capacity_rows = []
    over_total = 0
    for resource in sorted(inputs.capacity):
        used_by_day = result.resource_used.get(resource, {})
        for day in sorted(set(inputs.capacity[resource]) | set(used_by_day)):
            cap = inputs.capacity[resource].get(day, 0)
            used = used_by_day.get(day, 0)
            over = max(used - cap, 0)
            over_total += over
            pct = f"{used / cap * 100:.1f}" if cap else ""
            usable = "no" if day < inputs.plan_start_date else "yes"
            capacity_rows.append([resource, _iso(day), _qty(cap), _qty(used), _qty(cap - used),
                                  _qty(over), pct, usable])

    demand_units = sum(d.qty for d in demand)
    filled = totals["on_time"] + totals["late"]
    summary_rows = [
        ["plan_start_date", _iso(inputs.plan_start_date)],
        ["demand_lines", len(demand)],
        ["demand_units", demand_units],
        ["units_on_time", totals["on_time"]],
        ["units_late", totals["late"]],
        ["units_unfilled", totals["unfilled"]],
        ["fill_rate_pct", f"{filled / demand_units * 100:.1f}" if demand_units else ""],
        ["on_time_rate_pct", f"{totals['on_time'] / demand_units * 100:.1f}" if demand_units else ""],
        ["planned_shipments", len(shipment_rows)],
        ["units_shipped", sum(r[-1] for r in shipment_rows)],
        ["capacity_mode", "unconstrained" if result.unconstrained else "constrained"],
        ["build_late", "n/a" if result.unconstrained else ("allowed" if result.allow_late else "not allowed")],
    ]

    tables = {
        "demand_fulfillment.csv": (
            ["demand_id", "item", "location", "need_date", "demand_qty", "on_time_qty",
             "late_qty", "unfilled_qty", "last_arrival_date", "max_days_late", "status"],
            fulfilment_rows,
        ),
        "planned_shipments.csv": (
            ["shipment_id", "item", "from_location", "to_location", "ship_date",
             "arrival_date", "lead_time_days", "qty"],
            shipment_rows,
        ),
        "item_location_pegging.csv": (
            ["demand_id", "item", "demand_location", "need_date", "qty", "supply_location",
             "supply_type", "resource", "supply_date", "route", "shipment_ids", "arrival_date", "days_late"],
            pegging_rows,
        ),
        "capacity_utilization.csv": (
            ["resource", "date", "capacity_qty", "used_qty", "remaining_qty", "over_qty",
             "utilization_pct", "usable"],
            capacity_rows,
        ),
        "run_summary.csv": (["metric", "value"], summary_rows),
        "inventory_report.csv": (INVENTORY_COLUMNS, _inventory_rows(result)),
        "production_plan.csv": (
            ["location", "resource", "item", "production_end_date", "qty", "demand_qty", "wos_qty"],
            _production_rows(result),
        ),
    }
    if inputs.capacity:
        summary_rows.append(["capacity_over_qty", _qty(over_total)])
    if inputs.wos:
        summary_rows += [
            ["wos_targets", len(result.wos)],
            ["wos_lines", wos_totals["lines"]],
            ["wos_units", wos_totals["units"]],
            ["wos_units_on_time", wos_totals["on_time"]],
            ["wos_units_late", wos_totals["late"]],
            ["wos_units_unfilled", wos_totals["unfilled"]],
            ["wos_units_released", sum(p.released_qty for p in result.wos)],
        ]
        tables["wos_targets.csv"] = (
            ["item", "location", "date", "wos", "target_qty", "wos_demand_qty", "released_qty",
             "planned_qty", "held_qty", "held_pct"],
            [[p.target.item, p.target.location, _iso(p.target.date), p.target.wos, p.target.target_qty,
              p.wos_demand_qty, p.released_qty, p.planned_qty, p.held_qty,
              f"{p.held_qty / p.target.target_qty * 100:.1f}" if p.target.target_qty else ""]
             for p in result.wos],
        )
    if not inputs.capacity:
        # No capacity inputs, so production is unlimited and there's nothing to report against
        del tables["capacity_utilization.csv"]
    return tables


def write_tables(tables, folder):
    for name, (header, rows) in tables.items():
        with open(folder / name, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(rows)


OUTPUT_FILES = {
    "demand_fulfillment.csv": "On-time, late and unfilled units for each demand line",
    "production_plan.csv": "The build plan: units made by location, resource, item and production end date",
    "planned_shipments.csv": "Every shipment: lane, ship and arrival dates, units",
    "item_location_pegging.csv": "Which supply source each demand line's units came from",
    "capacity_utilization.csv": "Capacity used on each resource and day",
    "wos_targets.csv": "Each WOS target as a quantity, the WOS line planned for it, and stock held",
    "inventory_report.csv": "Projected stock for each item-location, week by week",
    "run_summary.csv": "The headline numbers in Results",
}


def _capacity_section(table, unconstrained, n):
    """Per-resource capacity totals, from the plan start."""
    header, rows = table
    col = {name: i for i, name in enumerate(header)}
    per = {}
    for row in rows:
        if row[col["usable"]] != "yes":
            continue
        cap, used, over = (Decimal(row[col[c]]) for c in ("capacity_qty", "used_qty", "over_qty"))
        total = per.setdefault(row[col["resource"]], {"cap": 0, "used": 0, "over": 0, "days_over": 0,
                                                         "peak": (0, "")})
        total["cap"] += cap
        total["used"] += used
        total["over"] += over
        total["days_over"] += 1 if over else 0
        if used > total["peak"][0]:
            total["peak"] = (used, row[col["date"]])
    out = [
        "## Capacity",
        "",
        "Over capacity is the capacity used above what's available. Only an unconstrained run "
        "can go over." if not unconstrained else
        "Over capacity is how much more each resource would need to make the plan without "
        "anything being late for capacity.",
        "",
        "| resource | capacity | used | used % | peak day used | over capacity | dates over |",
        "|---|---|---|---|---|---|---|",
    ]
    for resource in sorted(per):
        t = per[resource]
        pct = f"{t['used'] / t['cap'] * 100:.1f}%" if t["cap"] else ""
        peak = f"{_qty_text(t['peak'][0])} on {t['peak'][1]}" if t["peak"][1] else ""
        out.append(f"| {resource} | {_qty_text(t['cap'])} | {_qty_text(t['used'])} | {pct} | {peak} | "
                   f"{_qty_text(t['over'])} | {n(t['days_over'])} |")
    return out + [""]


def _wos_section(table, metrics, n):
    """How the weeks-of-supply targets were turned into quantities, and how they were met."""
    header, rows = table
    col = {name: i for i, name in enumerate(header)}
    per = {}
    for row in rows:
        t = per.setdefault((row[col["item"]], row[col["location"]]), {"count": 0, "target": 0, "held": 0, "met": 0})
        t["count"] += 1
        t["target"] += row[col["target_qty"]]
        t["held"] += row[col["held_qty"]]
        t["met"] += min(row[col["held_qty"]], row[col["target_qty"]])
    out = [
        "## Weeks of supply",
        "",
        "WOS targets from `wos.csv` were turned into quantities from need dates: a target's "
        "quantity is the forward demand that needs to leave its location in the `wos` weeks "
        "after the target's week (need date less the lead times still ahead). Demand already "
        "past due at the plan start isn't counted, because stock on hand goes to that backlog "
        "first, so targets are net of backlog. Those quantities were then planned like demand, as lines with "
        "`demand_id` **WOS**, and they use capacity. Each WOS line is the rise in the target "
        "since the last one. When a target falls, the stock above it is released for other "
        "demand. **Held** is WOS stock already at the location on the target date; WOS units "
        "built late only count once they arrive. The results above count real demand only. "
        "`wos_targets.csv` has every target.",
        "",
        "![Weeks-of-supply targets](wos_targets.png)",
        "",
        "| measure | value |",
        "|---|---|",
        f"| Targets | {n(metrics['wos_targets'])} |",
        f"| WOS lines planned | {n(metrics['wos_lines'])} |",
        f"| WOS units | {n(metrics['wos_units'])} |",
        f"| WOS units on time | {n(metrics['wos_units_on_time'])} |",
        f"| WOS units late | {n(metrics['wos_units_late'])} |",
        f"| WOS units unfilled | {n(metrics['wos_units_unfilled'])} |",
        f"| Units released by falling targets | {n(metrics['wos_units_released'])} |",
        "",
        "| item | location | targets | average target | average held | target held |",
        "|---|---|---|---|---|---|",
    ]
    for (item, location), t in sorted(per.items()):
        pct = f"{t['met'] / t['target'] * 100:.1f}%" if t["target"] else ""
        out.append(f"| {item} | {location} | {n(t['count'])} | {t['target'] / t['count']:,.0f} | "
                   f"{t['held'] / t['count']:,.0f} | {pct} |")
    return out + [""]


def write_summary(tables, inputs, scenario, folder):
    """summary.md: basic facts about the run, shown as the scenario's Summary page."""
    metrics = dict(tables["run_summary.csv"][1])
    header, rows = tables["demand_fulfillment.csv"]
    col = {name: i for i, name in enumerate(header)}
    status_lines, status_units = {}, {}
    for row in rows:
        if row[col["demand_id"]] == WOS_ID:
            continue  # WOS lines have their own section
        status = row[col["status"]]
        status_lines[status] = status_lines.get(status, 0) + 1
        status_units[status] = status_units.get(status, 0) + row[col["demand_qty"]]

    def n(value):
        return f"{value:,}" if isinstance(value, int) else str(value)

    capacity_days = sum(len(days) for days in inputs.capacity.values())
    unconstrained = metrics["capacity_mode"] == "unconstrained"
    lines = [
        f"# Scenario summary: {scenario}",
        "",
        f"Plan start **{metrics['plan_start_date']}**. "
        f"{n(metrics['demand_lines'])} demand lines for {n(metrics['demand_units'])} units.",
        "",
    ]
    if unconstrained:
        lines += [
            "> **Unconstrained run.** Capacity didn't limit production. Every item was made just",
            "> in time, and the capacity it used was booked to its top-priority resource. Used",
            "> capacity can go over what's available, so this run shows how much capacity the",
            "> plan really needs. Late units here come from lead times and stock, not capacity.",
            "",
        ]
    elif metrics["build_late"] == "not allowed":
        lines += [
            "> **Building late not allowed.** Production only used capacity on or before each",
            "> demand's need date, so demand that capacity couldn't meet in time is unfilled",
            "> rather than late. Past-due demand can't be built at all, so it's unfilled unless",
            "> stock covers it. Late units here come from lead times and stock.",
            "",
        ]
    lines += [
        "![Fill rate](run_summary.png)",
        "",
        "## Results",
        "",
        "| measure | value |",
        "|---|---|",
        f"| Fill rate | {metrics['fill_rate_pct']}% |",
        f"| On-time rate | {metrics['on_time_rate_pct']}% |",
        f"| Units on time | {n(metrics['units_on_time'])} |",
        f"| Units late | {n(metrics['units_late'])} |",
        f"| Units unfilled | {n(metrics['units_unfilled'])} |",
        f"| Planned shipments | {n(metrics['planned_shipments'])} |",
        f"| Units shipped (all lanes) | {n(metrics['units_shipped'])} |",
        f"| Capacity | {'unconstrained (recorded, not limiting)' if unconstrained else 'constrained'} |",
        f"| Building late | {metrics['build_late'] if not unconstrained else 'n/a (unconstrained)'} |",
        "",
        "## Demand lines by status",
        "",
        "A line is late if any of its units arrive late, so these units don't match the results above.",
        "",
        "| status | lines | units |",
        "|---|---|---|",
    ]
    for status in ("on time", "late", "partly filled", "unfilled"):
        if status in status_lines:
            lines.append(f"| {status} | {n(status_lines[status])} | {n(status_units[status])} |")
    lines += [
        "",
    ]
    if "capacity_utilization.csv" in tables:
        lines += _capacity_section(tables["capacity_utilization.csv"], unconstrained, n)
    if "wos_targets.csv" in tables:
        lines += _wos_section(tables["wos_targets.csv"], metrics, n)
    lines += [
        "## Inputs used",
        "",
        "| input | count |",
        "|---|---|",
        f"| Demand lines | {n(len(inputs.demand))} |",
        f"| Item-locations with stock | {n(len(inputs.onhand))} ({n(sum(inputs.onhand.values()))} units) |",
        f"| Genesis item-locations | {n(len(inputs.genesis))} |",
        f"| Lanes | {n(len(inputs.lanes))} |",
        f"| Capacity resources | {n(len(inputs.capacity)) if inputs.capacity else 'none (production unlimited)'} |",
        f"| Capacity days | {n(capacity_days)} |",
        f"| Item-locations made on a resource | {n(len(inputs.resources))} of {n(len(inputs.genesis))} genesis |",
        f"| WOS targets | {n(sum(len(days) for days in inputs.wos.values())) if inputs.wos else 'none'} |",
        "",
        "## Output files",
        "",
        "| file | what it holds |",
        "|---|---|",
    ]
    lines += [f"| `{name}` | {about} |" for name, about in OUTPUT_FILES.items() if name in tables]
    (folder / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
