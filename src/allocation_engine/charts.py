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
    rows = _rows(table)
    fig, ax = _figure(3.8, "Demand by need month", "Units on time, late and unfilled")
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


def chart_pegging(table, path):
    rows = _rows(table)
    source = defaultdict(Counter)
    for r in rows:
        status = "late" if _num(r["days_late"]) > 0 else "on time"
        source[f"{r['supply_location']} · {r['supply_type']}"][status] += _num(r["qty"])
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


def chart_capacity(table, path):
    rows = [r for r in _rows(table) if r["date"]]
    fig, ax = _figure(3.8, "Production by month", "Units made at genesis locations, against their capacity")
    used, capacity = Counter(), Counter()
    limited = False
    for r in rows:
        month = _month_of(r["date"])
        used[month] += _num(r["used_qty"])
        if r["capacity_qty"] != "unlimited" and r["usable"] == "yes":
            capacity[month] += _num(r["capacity_qty"])
            limited = True
    months = _months(set(used) | set(capacity))
    if not months:
        _empty(ax, "Nothing was produced")
    else:
        _monthly_columns(fig, ax, months, [("Used", SLOTS[0], used)])
        names, colors = ["Used"], [SLOTS[0]]
        if limited:
            ax.step(range(len(months)), [capacity.get(m, 0) for m in months], where="mid",
                    color=SLOTS[1], linewidth=2 * 72 / DPI, solid_joinstyle="round")
            names.append("Capacity")
            colors.append(SLOTS[1])
        else:
            fig.texts[1].set_text("Units made at genesis locations (capacity is unlimited)")
        _legend(fig, names, colors, 0.83)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.72, bottom=0.12)
    _save(fig, path)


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
}


def write_charts(tables, folder):
    """Write <table name>.png beside each output CSV that was made."""
    for name, draw in CHARTS.items():
        if name in tables:
            draw(tables[name], folder / name.replace(".csv", ".png"))
