"""Turn a solved plan into the output tables.

Every table is sorted on fixed keys and dates are written as YYYY-MM-DD, so the same
plan always produces byte-for-byte identical files.
"""

import csv


def _iso(day):
    return day.isoformat() if day else ""


def _qty(value):
    """A capacity amount without float noise: 12, 0.5, 7.25."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _days_late(arrival, need):
    return max(0, (arrival - need).days)


def build_tables(result):
    """Return {file name: (header, rows)} for every output file."""
    inputs = result.inputs
    demand = sorted(inputs.demand, key=lambda d: (d.need_date, d.item, d.location, d.demand_id))

    # Planned shipments: every hop of every piece, combined when they share a lane and dates
    shipments = {}
    for d in demand:
        for piece in result.pieces[d.demand_id]:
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
    for d in demand:
        on_time = late = 0
        last_arrival, worst = None, 0
        for piece in result.pieces[d.demand_id]:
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
        totals["on_time"] += on_time
        totals["late"] += late
        totals["unfilled"] += unfilled

    # Capacity utilisation for every resource and day in capacity.csv
    capacity_rows = []
    for resource in sorted(inputs.capacity):
        used_by_day = result.resource_used.get(resource, {})
        for day, cap in sorted(inputs.capacity[resource].items()):
            used = used_by_day.get(day, 0)
            pct = f"{used / cap * 100:.1f}" if cap else ""
            usable = "no" if day < inputs.plan_start_date else "yes"
            capacity_rows.append([resource, _iso(day), _qty(cap), _qty(used), _qty(cap - used), pct, usable])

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
            ["resource", "date", "capacity_qty", "used_qty", "remaining_qty",
             "utilization_pct", "usable"],
            capacity_rows,
        ),
        "run_summary.csv": (["metric", "value"], summary_rows),
    }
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
    "planned_shipments.csv": "Every shipment: lane, ship and arrival dates, units",
    "item_location_pegging.csv": "Which supply source each demand line's units came from",
    "capacity_utilization.csv": "Capacity used on each resource and day",
    "run_summary.csv": "The headline numbers in Results",
}


def write_summary(tables, inputs, scenario, folder):
    """summary.md: basic facts about the run, shown as the scenario's Summary page."""
    metrics = dict(tables["run_summary.csv"][1])
    header, rows = tables["demand_fulfillment.csv"]
    col = {name: i for i, name in enumerate(header)}
    status_lines, status_units = {}, {}
    for row in rows:
        status = row[col["status"]]
        status_lines[status] = status_lines.get(status, 0) + 1
        status_units[status] = status_units.get(status, 0) + row[col["demand_qty"]]

    def n(value):
        return f"{value:,}" if isinstance(value, int) else str(value)

    capacity_days = sum(len(days) for days in inputs.capacity.values())
    lines = [
        f"# Scenario summary: {scenario}",
        "",
        f"Plan start **{metrics['plan_start_date']}**. "
        f"{n(metrics['demand_lines'])} demand lines for {n(metrics['demand_units'])} units.",
        "",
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
        "",
        "## Output files",
        "",
        "| file | what it holds |",
        "|---|---|",
    ]
    lines += [f"| `{name}` | {about} |" for name, about in OUTPUT_FILES.items() if name in tables]
    (folder / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
