"""A PNG chart for each output table.

Styling follows the reference palette in the dataviz guidelines: status colors for
on time / late / unfilled, categorical slots in fixed order for everything else,
thin marks, hairline gridlines and a 2px surface-colored gap between stacked parts.
Charts are static images, so the legend and axis labels carry identity.
"""

from collections import Counter, defaultdict
from datetime import date

import matplotlib

matplotlib.use("Agg")  # no screen needed
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.dates import AutoDateLocator, DateFormatter  # noqa: E402
from matplotlib.ticker import FuncFormatter, MaxNLocator  # noqa: E402

DPI = 110
WIDTH_IN = 10
SURFACE = "#ffffff"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
STATUS = {"on time": "#0aac23", "late": "#fbb315", "unfilled": "#dc3c3d"}
INSIDE_LABEL = {"on time": "#ffffff", "late": "#0b0b0b", "unfilled": "#ffffff"}
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
OTHER = "#b4b4b4"
GAP_PT = 2 * 72 / DPI  # a 2px surface gap, in points
MAX_BAR_PX = 24

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "font.size": 10,
    "axes.edgecolor": AXIS,
    "axes.labelcolor": INK_2,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "svg.hashsalt": "unallocated",
})


# ---------- helpers ----------

def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _compact(value, _pos=None):
    if abs(value) >= 10_000:
        return f"{value / 1000:,.0f}K"
    return f"{value:,.0f}"


def _months(keys):
    """Every month from the first key to the last, as (year, month)."""
    if not keys:
        return []
    (y, m), end = min(keys), max(keys)
    out = []
    while (y, m) <= end:
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _month_of(iso):
    return (int(iso[:4]), int(iso[5:7])) if iso else None


def _month_label(ym):
    return date(ym[0], ym[1], 1).strftime("%b %Y")


def _figure(height_in, title, subtitle):
    fig, ax = plt.subplots(figsize=(WIDTH_IN, height_in), dpi=DPI)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    fig.text(0.01, 0.97, title, color=INK, fontsize=12, fontweight="bold", va="top")
    fig.text(0.01, 0.97 - 0.32 / height_in, subtitle, color=INK_2, fontsize=10, va="top")
    return fig, ax


def _value_axis(ax, axis="y"):
    target = ax.yaxis if axis == "y" else ax.xaxis
    target.set_major_formatter(FuncFormatter(_compact))
    target.set_major_locator(MaxNLocator(nbins=5, integer=True))
    ax.grid(axis=axis, color=GRID, linewidth=1 * 72 / DPI)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def _legend(fig, names, colors, y):
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors]
    fig.legend(handles, names, loc="upper left", bbox_to_anchor=(0.005, y), ncol=len(names),
               frameon=False, fontsize=9, labelcolor=INK_2, handlelength=1, handleheight=1,
               columnspacing=1.4, borderaxespad=0)


def _bar_width(ax_width_px, slots):
    slot_px = ax_width_px / max(slots, 1)
    return min(MAX_BAR_PX / slot_px, 0.7)


def _monthly_columns(fig, ax, months, series):
    """Stacked monthly columns. series = [(name, color, {month: value})]."""
    x = list(range(len(months)))
    width = _bar_width(fig.get_figwidth() * DPI * 0.9, len(months))
    bottom = [0.0] * len(months)
    for _, color, values in series:
        heights = [values.get(m, 0) for m in months]
        ax.bar(x, heights, width, bottom=bottom, color=color, edgecolor=SURFACE, linewidth=GAP_PT)
        bottom = [b + h for b, h in zip(bottom, heights)]
    step = max(1, -(-len(months) // 12))
    ax.set_xticks(x[::step], [_month_label(m) for m in months[::step]])
    ax.set_xlim(-0.6, len(months) - 0.4)
    _value_axis(ax)


def _empty(ax, message):
    ax.axis("off")
    ax.text(0.5, 0.5, message, ha="center", va="center", color=INK_2, transform=ax.transAxes)


def _save(fig, path):
    fig.savefig(path, dpi=DPI, facecolor=SURFACE, metadata={"Software": None})
    plt.close(fig)


def _rows(table):
    header, rows = table
    return [dict(zip(header, row)) for row in rows]


# ---------- one chart per output ----------

def chart_demand_fulfillment(table, path):
    rows = [r for r in _rows(table) if r["demand_id"] != "WOS"]
    has_wos = len(rows) < len(table[1])
    fig, ax = _figure(3.8, "Demand by need month", "Units on time, late and unfilled"
                      + (" (WOS lines not included)" if has_wos else ""))
    by_status = {s: Counter() for s in STATUS}
    for r in rows:
        month = _month_of(r["need_date"])
        by_status["on time"][month] += _num(r["on_time_qty"])
        by_status["late"][month] += _num(r["late_qty"])
        by_status["unfilled"][month] += _num(r["unfilled_qty"])
    months = _months({_month_of(r["need_date"]) for r in rows})
    shown = [s for s in STATUS if sum(by_status[s].values())]
    if not months:
        _empty(ax, "No demand")
    else:
        _monthly_columns(fig, ax, months, [(s, STATUS[s], by_status[s]) for s in shown])
        _legend(fig, [s.capitalize() for s in shown], [STATUS[s] for s in shown], 0.83)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.72, bottom=0.12)
    _save(fig, path)


def chart_planned_shipments(table, path):
    rows = _rows(table)
    fig, ax = _figure(3.8, "Planned shipments by ship month", "Units shipped on each lane")
    lane_month = defaultdict(Counter)
    for r in rows:
        lane_month[f"{r['from_location']} → {r['to_location']}"][_month_of(r["ship_date"])] += _num(r["qty"])
    months = _months({m for counts in lane_month.values() for m in counts})
    if not months:
        _empty(ax, "No planned shipments: all demand was met from stock at its own location")
    else:
        # Color follows the lane (alphabetical), never its rank; the smallest lanes fold into Other
        totals = {lane: sum(c.values()) for lane, c in lane_month.items()}
        keep = sorted(sorted(totals, key=lambda l: (-totals[l], l))[:7]) if len(totals) > 8 else sorted(totals)
        series = [(lane, SLOTS[i], lane_month[lane]) for i, lane in enumerate(keep)]
        other = Counter()
        for lane in totals:
            if lane not in keep:
                other.update(lane_month[lane])
        if other:
            series.append(("Other lanes", OTHER, other))
        _monthly_columns(fig, ax, months, series)
        _legend(fig, [s[0] for s in series], [s[1] for s in series], 0.83)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.72, bottom=0.12)
    _save(fig, path)


def chart_production(table, path):
    """Units built each month, stacked by resource (or location, for unlimited production)."""
    rows = _rows(table)
    fig, ax = _figure(3.8, "Production plan by month", "Units built on each resource, by production end month")
    by_source = defaultdict(Counter)
    for r in rows:
        source = r["resource"] or f"{r['location']} (unlimited)"
        by_source[source][_month_of(r["production_end_date"])] += _num(r["qty"])
    months = _months({m for counts in by_source.values() for m in counts})
    if not months:
        _empty(ax, "Nothing is built: all demand is met from stock")
    else:
        # Color follows the resource (alphabetical), never its rank; past 8 the smallest fold into Other
        totals = {s: sum(c.values()) for s, c in by_source.items()}
        keep = sorted(sorted(totals, key=lambda s: (-totals[s], s))[:7]) if len(totals) > 8 else sorted(totals)
        series = [(s, SLOTS[i], by_source[s]) for i, s in enumerate(keep)]
        other = Counter()
        for s in totals:
            if s not in keep:
                other.update(by_source[s])
        if other:
            series.append(("Other", OTHER, other))
        _monthly_columns(fig, ax, months, series)
        _legend(fig, [s[0] for s in series], [s[1] for s in series], 0.83)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.72, bottom=0.12)
    _save(fig, path)


def chart_pegging(table, path):
    rows = _rows(table)
    source = defaultdict(Counter)
    for r in rows:
        status = "late" if _num(r["days_late"]) > 0 else "on time"
        how = r.get("resource") or r["supply_type"]
        source[f"{r['supply_location']} · {how}"][status] += _num(r["qty"])
    names = sorted(source, key=lambda s: (-sum(source[s].values()), s))[:10]
    height = 1.6 + 0.42 * max(len(names), 1)
    fig, ax = _figure(height, "Where demand is supplied from", "Units pegged to each supply source")
    if not names:
        _empty(ax, "No demand was supplied")
    else:
        y = list(range(len(names)))[::-1]
        thickness = min(MAX_BAR_PX / (0.42 * DPI), 0.7)
        left = [0.0] * len(names)
        shown = [s for s in ("on time", "late") if any(source[n][s] for n in names)]
        for status in shown:
            widths = [source[n][status] for n in names]
            ax.barh(y, widths, thickness, left=left, color=STATUS[status], edgecolor=SURFACE, linewidth=GAP_PT)
            left = [a + b for a, b in zip(left, widths)]
        for yi, total in zip(y, left):
            ax.text(total, yi, f"  {_compact(total)}", va="center", color=INK, fontsize=9)
        ax.set_yticks(y, names)
        ax.set_xlim(0, max(left) * 1.12)
        _value_axis(ax, "x")
        _legend(fig, [s.capitalize() for s in shown], [STATUS[s] for s in shown], 1 - 0.62 / height)
    fig.subplots_adjust(left=0.24, right=0.98, top=1 - 0.95 / height, bottom=0.45 / height)
    _save(fig, path)


MAX_RESOURCES = 12
PANEL_IN = 1.35  # height of one resource's panel


def chart_capacity(table, path, unconstrained=False):
    """Small multiples, one panel per resource: capacity used on each date against capacity.

    Panels share the date axis. Each has its own value scale, so a small resource's
    used-vs-capacity gap stays readable next to a big one. Only usable dates (from the
    plan start) are drawn.
    """
    rows = [r for r in _rows(table) if r["usable"] == "yes"]
    by_resource = defaultdict(dict)  # resource -> {date: (used, capacity)}
    for r in rows:
        by_resource[r["resource"]][date.fromisoformat(r["date"])] = (_num(r["used_qty"]), _num(r["capacity_qty"]))
    names = sorted(by_resource)
    hidden = len(names) - MAX_RESOURCES
    names = names[:MAX_RESOURCES]

    subtitle = "Capacity used on each date against the capacity available, from the plan start"
    if unconstrained:
        subtitle = "Unconstrained run: capacity the plan needs on each date, against what's available"
    if hidden > 0:
        subtitle += f" (first {MAX_RESOURCES} resources; {hidden} more in the table)"
    if not names:
        fig, ax = _figure(3.0, "Capacity used by resource", subtitle)
        _empty(ax, "No usable capacity")
        fig.subplots_adjust(left=0.06, right=0.99, top=0.72, bottom=0.12)
        _save(fig, path)
        return

    fig, axes, height = _panel_figure(len(names), "Capacity used by resource", subtitle)
    width = _date_bar_width(fig, {d for days in by_resource.values() for d in days})

    any_over = False
    for ax, name in zip(axes, names):
        ax.set_facecolor(SURFACE)
        days = sorted(by_resource[name])
        used = [by_resource[name][d][0] for d in days]
        cap = [by_resource[name][d][1] for d in days]
        within = [min(u, c) for u, c in zip(used, cap)]
        over = [max(u - c, 0) for u, c in zip(used, cap)]
        any_over = any_over or any(over)
        ax.bar(days, within, width, color=SLOTS[0])
        if any(over):
            ax.bar(days, over, width, bottom=within, color=STATUS["unfilled"])
        ax.step(days, cap, where="mid", color=SLOTS[1], linewidth=2 * 72 / DPI, solid_joinstyle="round")
        total_cap = sum(cap)
        pct = sum(used) / total_cap * 100 if total_cap else 0
        ax.set_title(f"{name}  ·  {pct:.1f}% used", loc="left", color=INK, fontsize=10, pad=4)
        _value_axis(ax)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=3, integer=True))
        ax.set_ylim(0, max(cap + used) * 1.15 or 1)
    names_, colors = ["Used", "Capacity"], [SLOTS[0], SLOTS[1]]
    if any_over:
        names_.insert(1, "Over capacity")
        colors.insert(1, STATUS["unfilled"])
    _finish_panels(fig, axes, height, names_, colors, path)


PANEL_HEADER_IN, PANEL_FOOTER_IN = 1.3, 0.4


def _panel_figure(count, title, subtitle):
    """A figure with `count` stacked panels sharing a date axis. Returns (fig, axes, height)."""
    height = PANEL_HEADER_IN + PANEL_FOOTER_IN + PANEL_IN * count
    fig, axes = plt.subplots(count, 1, figsize=(WIDTH_IN, height), dpi=DPI, sharex=True, squeeze=False)
    axes = [row[0] for row in axes]
    fig.patch.set_facecolor(SURFACE)
    fig.text(0.01, 1 - 0.12 / height, title, color=INK, fontsize=12, fontweight="bold", va="top")
    fig.text(0.01, 1 - 0.44 / height, subtitle, color=INK_2, fontsize=10, va="top")
    for ax in axes:
        ax.set_facecolor(SURFACE)
    return fig, axes, height


def _date_bar_width(fig, dates):
    """Bar width in days: 70% of the gap between dates, and never over MAX_BAR_PX."""
    dates = sorted(dates)
    gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
    step_days = min(gaps) if gaps else 1
    plot_px = fig.get_figwidth() * DPI * 0.86
    span_days = max((dates[-1] - dates[0]).days + step_days, 1)
    return min(step_days * 0.7, MAX_BAR_PX / plot_px * span_days)


def _finish_panels(fig, axes, height, legend_names, legend_colors, path):
    axes[-1].xaxis.set_major_formatter(DateFormatter("%b %Y"))
    axes[-1].xaxis.set_major_locator(AutoDateLocator(maxticks=12))
    _legend(fig, legend_names, legend_colors, 1 - 0.72 / height)
    fig.subplots_adjust(left=0.07, right=0.99, top=1 - PANEL_HEADER_IN / height,
                        bottom=PANEL_FOOTER_IN / height, hspace=0.55)
    _save(fig, path)


def chart_wos(table, path):
    """One panel per item-location: stock held for WOS on each target date, against the target."""
    by_key = defaultdict(dict)  # "item at location" -> {date: (held, target)}
    for r in _rows(table):
        by_key[f"{r['item']} at {r['location']}"][date.fromisoformat(r["date"])] = (
            _num(r["held_qty"]), _num(r["target_qty"]))
    names = sorted(by_key)
    hidden = len(names) - MAX_RESOURCES
    names = names[:MAX_RESOURCES]
    subtitle = "Stock held for weeks of supply on each target date, against the target quantity"
    if hidden > 0:
        subtitle += f" (first {MAX_RESOURCES}; {hidden} more in the table)"
    if not names:
        fig, ax = _figure(3.0, "Weeks-of-supply targets", subtitle)
        _empty(ax, "No WOS targets")
        fig.subplots_adjust(left=0.06, right=0.99, top=0.72, bottom=0.12)
        _save(fig, path)
        return
    fig, axes, height = _panel_figure(len(names), "Weeks-of-supply targets", subtitle)
    width = _date_bar_width(fig, {d for days in by_key.values() for d in days})
    for ax, name in zip(axes, names):
        days = sorted(by_key[name])
        held = [by_key[name][d][0] for d in days]
        target = [by_key[name][d][1] for d in days]
        ax.bar(days, held, width, color=SLOTS[0])
        ax.step(days, target, where="mid", color=SLOTS[1], linewidth=2 * 72 / DPI, solid_joinstyle="round")
        met = sum(min(h, t) for h, t in zip(held, target)) / sum(target) * 100 if sum(target) else 0
        ax.set_title(f"{name}  ·  {met:.1f}% of target held", loc="left", color=INK, fontsize=10, pad=4)
        _value_axis(ax)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=3, integer=True))
        ax.set_ylim(0, max(held + target) * 1.15 or 1)
    _finish_panels(fig, axes, height, ["Stock held", "Target"], [SLOTS[0], SLOTS[1]], path)


def chart_run_summary(table, path):
    values = {r["metric"]: r["value"] for r in _rows(table)}
    parts = [("on time", _num(values.get("units_on_time"))), ("late", _num(values.get("units_late"))),
             ("unfilled", _num(values.get("units_unfilled")))]
    total = sum(v for _, v in parts)
    fill = values.get("fill_rate_pct", "")
    on_time = values.get("on_time_rate_pct", "")
    fig, ax = _figure(1.45, f"Fill rate {fill}% · on time {on_time}%",
                      f"{_compact(total)} demand units")
    ax.axis("off")
    if total:
        left = 0.0
        for name, value in parts:
            if not value:
                continue
            ax.barh(0, value, 0.8, left=left, color=STATUS[name], edgecolor=SURFACE, linewidth=GAP_PT)
            share = value / total * 100
            label = f"{share:.1f}%"
            if value / total > 0.08:  # only label blocks wide enough to hold it
                ax.text(left + total * 0.008, 0, label, va="center", color=INSIDE_LABEL[name],
                        fontsize=10, fontweight="bold")
            left += value
        ax.set_xlim(0, total)
        shown = [(n, v) for n, v in parts if v]
        _legend(fig, [f"{n.capitalize()} {_compact(v)}" for n, v in shown],
                [STATUS[n] for n, _ in shown], 0.2)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.52, bottom=0.27)
    _save(fig, path)


CHARTS = {
    "demand_fulfillment.csv": chart_demand_fulfillment,
    "planned_shipments.csv": chart_planned_shipments,
    "item_location_pegging.csv": chart_pegging,
    "capacity_utilization.csv": chart_capacity,
    "run_summary.csv": chart_run_summary,
    "production_plan.csv": chart_production,
    "wos_targets.csv": chart_wos,
}


def write_charts(tables, folder):
    """Write <table name>.png beside each output CSV that was made."""
    unconstrained = ("capacity_mode", "unconstrained") in [tuple(r) for r in tables["run_summary.csv"][1]]
    for name, draw in CHARTS.items():
        if name not in tables:
            continue
        target = folder / name.replace(".csv", ".png")
        if draw is chart_capacity:
            draw(tables[name], target, unconstrained)
        else:
            draw(tables[name], target)


def inventory_chart_png(rows, item, location):
    """PNG bytes: one item-location's closing stock each week, with its WOS target if any.

    Drawn on request by the web app, so it uses a Figure directly (no pyplot state,
    which isn't safe across threads). `rows` are inventory_report.csv rows as dicts.
    """
    from io import BytesIO

    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle

    rows = [r for r in rows if r["item"] == item and r["location"] == location]
    height = 3.8
    fig = Figure(figsize=(WIDTH_IN, height), dpi=DPI)
    fig.patch.set_facecolor(SURFACE)
    ax = fig.add_subplot()
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    fig.text(0.01, 0.97, f"Inventory: {item} at {location}", color=INK, fontsize=12,
             fontweight="bold", va="top")
    fig.text(0.01, 0.97 - 0.32 / height, "Closing stock each week over the plan", color=INK_2,
             fontsize=10, va="top")
    if not rows:
        ax.axis("off")
        ax.text(0.5, 0.5, "No inventory rows", ha="center", va="center", color=INK_2, transform=ax.transAxes)
    else:
        days = [date.fromisoformat(r["week_start"]) for r in rows]
        closing = [_num(r["closing_qty"]) for r in rows]
        width = _date_bar_width(fig, days)
        ax.bar(days, closing, width, color=SLOTS[0])
        names, colors = ["Closing stock"], [SLOTS[0]]
        targets = [(d, _num(r["wos_target_qty"])) for d, r in zip(days, rows) if r["wos_target_qty"] != ""]
        if targets:
            ax.step([d for d, _ in targets], [t for _, t in targets], where="mid", color=SLOTS[1],
                    linewidth=2 * 72 / DPI, solid_joinstyle="round")
            names.append("WOS target")
            colors.append(SLOTS[1])
        _value_axis(ax)
        ax.set_ylim(0, max(closing + [t for _, t in targets] + [1]) * 1.15)
        if not any(closing) and not targets:
            ax.text(0.5, 0.5, "No stock at the end of any week: everything made or received ships the same week",
                    ha="center", va="center", color=INK_2, transform=ax.transAxes)
        ax.xaxis.set_major_formatter(DateFormatter("%b %Y"))
        ax.xaxis.set_major_locator(AutoDateLocator(maxticks=12))
        handles = [Rectangle((0, 0), 1, 1, color=c) for c in colors]
        fig.legend(handles, names, loc="upper left", bbox_to_anchor=(0.005, 0.83), ncol=len(names),
                   frameon=False, fontsize=9, labelcolor=INK_2, handlelength=1, handleheight=1,
                   columnspacing=1.4, borderaxespad=0)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.72, bottom=0.12)
    out = BytesIO()
    fig.savefig(out, format="png", dpi=DPI, facecolor=SURFACE, metadata={"Software": None})
    return out.getvalue()
