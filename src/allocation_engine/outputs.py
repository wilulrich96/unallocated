"""Turn a solved plan into the output tables.

Every table is sorted on fixed keys and dates are written as YYYY-MM-DD, so the same
plan always produces byte-for-byte identical files.
"""

import csv


def _iso(day):
    return day.isoformat() if day else ""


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
                piece.supply_location, piece.supply_type, _iso(piece.supply_date),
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

    # Capacity utilisation for every genesis location
    capacity_rows = []
    for key in sorted(inputs.genesis):
        made = result.production.get(key, {})
        if key in inputs.capacity:
            for day, cap in sorted(inputs.capacity[key].items()):
                used = made.get(day, 0)
                pct = f"{used / cap * 100:.1f}" if cap else ""
                usable = "no" if day < inputs.plan_start_date else "yes"
                capacity_rows.append([key[0], key[1], _iso(day), cap, used, cap - used, pct, usable])
        elif made:
            for day, used in sorted(made.items()):
                capacity_rows.append([key[0], key[1], _iso(day), "unlimited", used, "", "", "yes"])
        else:
            capacity_rows.append([key[0], key[1], "", "unlimited", 0, "", "", "yes"])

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

    return {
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
             "supply_type", "supply_date", "route", "shipment_ids", "arrival_date", "days_late"],
            pegging_rows,
        ),
        "capacity_utilization.csv": (
            ["item", "location", "date", "capacity_qty", "used_qty", "remaining_qty",
             "utilization_pct", "usable"],
            capacity_rows,
        ),
        "run_summary.csv": (["metric", "value"], summary_rows),
    }


def write_tables(tables, folder):
    for name, (header, rows) in tables.items():
        with open(folder / name, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(rows)
