"""Read and check the solver input files.

Every file in solver_inputs/ must match the exact format in docs/solver_inputs.md.
All problems are collected and reported together, so they can be fixed in one pass.
"""

import csv
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED_FILES = ("demand.csv", "item_location.csv", "settings.csv")

# file -> (required columns, optional columns)
COLUMNS = {
    "demand.csv": (("item", "location", "need_date", "demand_qty"), ()),
    "item_location.csv": (("item", "location", "genesis", "onhand_qty"), ()),
    "lanes.csv": (("item", "from_location", "to_location", "lead_time_days"), ("priority",)),
    "capacity.csv": (("resource", "date", "capacity_qty"), ()),
    "item_resource.csv": (("item", "location", "resource"), ("usage_qty", "priority")),
    "settings.csv": (("setting", "value"), ()),
    "wos.csv": (("item", "location", "date", "wos"), ()),
}

SETTINGS = ("plan_start_date",)


class InputError(Exception):
    """The inputs don't match the required format. `problems` lists every issue found."""

    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("\n".join(self.problems))


@dataclass(frozen=True)
class Demand:
    demand_id: str  # e.g. "D0002" for the first data row (line 2) of demand.csv
    item: str
    location: str
    need_date: date
    qty: int


@dataclass(frozen=True)
class Lane:
    item: str
    from_location: str
    to_location: str
    lead_time_days: int
    priority: int
    line: int  # last tie-break, so the order never depends on anything but the file


@dataclass(frozen=True)
class ResourceUse:
    """One way to make an item: on this resource, using usage_qty capacity per unit."""

    resource: str
    usage_qty: Decimal
    priority: int
    line: int  # last tie-break, so the order never depends on anything but the file


@dataclass
class Inputs:
    plan_start_date: date
    demand: list
    onhand: dict  # (item, location) -> units on hand at the plan start
    genesis: set  # {(item, location)} that can make new units
    lanes: list
    capacity: dict = field(default_factory=dict)  # resource -> {date: Decimal capacity}
    resources: dict = field(default_factory=dict)  # (item, location) -> [ResourceUse]
    wos: dict = field(default_factory=dict)  # (item, location) -> {date: weeks of supply}
    item_locations: set = field(default_factory=set)  # every (item, location) in item_location.csv


_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_US = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def parse_date(text):
    """YYYY-MM-DD or M/D/YYYY (month first). Returns None if it isn't a valid date."""
    if m := _ISO.match(text):
        y, mo, d = m.groups()
    elif m := _US.match(text):
        mo, d, y = m.groups()
    else:
        return None
    try:
        return date(int(y), int(mo), int(d))
    except ValueError:
        return None


class _Checker:
    """Collects problems while converting text values."""

    def __init__(self):
        self.problems = []

    def add(self, where, message):
        self.problems.append(f"{where}: {message}")

    def text(self, where, row, column):
        value = row[column]
        if value == "":
            self.add(where, f"{column} is blank")
        return value

    def whole_number(self, where, row, column, minimum, blank_as=None):
        value = row[column]
        if value == "" and blank_as is not None:
            return blank_as
        if re.fullmatch(r"-?\d+", value) and int(value) >= minimum:
            return int(value)
        self.add(where, f"{column} must be a whole number of at least {minimum}, got {value!r}")
        return None

    def number(self, where, row, column, minimum, blank_as=None, above=False):
        """A decimal number such as 12 or 0.5, at least `minimum` (or above it)."""
        value = row[column]
        if value == "" and blank_as is not None:
            return blank_as
        try:
            parsed = Decimal(value)
        except InvalidOperation:
            parsed = None
        if parsed is not None and parsed.is_finite() and (parsed > minimum if above else parsed >= minimum):
            return parsed
        rule = f"more than {minimum}" if above else f"at least {minimum}"
        self.add(where, f"{column} must be a number {rule}, got {value!r}")
        return None

    def a_date(self, where, row, column):
        parsed = parse_date(row[column])
        if parsed is None:
            self.add(where, f"{column} must be a date like 2024-05-30 or 5/30/2024, got {row[column]!r}")
        return parsed


def _read(path, check):
    """Rows of one CSV as dicts, with values trimmed. Checks the header first."""
    required, optional = COLUMNS[path.name]
    with open(path, newline="", encoding="utf-8-sig") as f:
        lines = list(csv.reader(f))
    if not lines:
        check.add(path.name, "file is empty")
        return []

    header = [h.strip() for h in lines[0]]
    missing = [c for c in required if c not in header]
    unknown = [c for c in header if c not in required + optional]
    duplicated = sorted({c for c in header if header.count(c) > 1})
    if missing:
        check.add(path.name, f"missing column(s): {', '.join(missing)}")
    if unknown:
        check.add(path.name, f"unknown column(s): {', '.join(unknown)}")
    if duplicated:
        check.add(path.name, f"repeated column(s): {', '.join(duplicated)}")
    if missing or unknown or duplicated:
        return []

    rows = []
    for line_no, values in enumerate(lines[1:], start=2):
        if not any(v.strip() for v in values):
            continue  # skip fully blank lines
        if len(values) != len(header):
            check.add(f"{path.name} line {line_no}", f"has {len(values)} values, expected {len(header)}")
            continue
        row = {h: v.strip() for h, v in zip(header, values)}
        row.update({c: "" for c in optional if c not in row})
        rows.append((line_no, row))
    return rows


def load_inputs(inputs_dir):
    """Read solver_inputs/ and return an Inputs, or raise InputError listing every problem."""
    inputs_dir = Path(inputs_dir)
    check = _Checker()

    if not inputs_dir.is_dir():
        raise InputError([f"no solver_inputs folder at {inputs_dir}"])
    missing_files = [name for name in REQUIRED_FILES if not (inputs_dir / name).is_file()]
    if missing_files:
        raise InputError([f"missing required file: {name}" for name in missing_files])

    # settings.csv
    settings = {}
    for line_no, row in _read(inputs_dir / "settings.csv", check):
        where = f"settings.csv line {line_no}"
        name = row["setting"]
        if name not in SETTINGS:
            check.add(where, f"unknown setting {name!r} (expected: {', '.join(SETTINGS)})")
        elif name in settings:
            check.add(where, f"{name} is set more than once")
        else:
            settings[name] = (where, row)
    plan_start_date = None
    if "plan_start_date" in settings:
        where, row = settings["plan_start_date"]
        plan_start_date = check.a_date(where, row, "value")
    elif not check.problems:
        check.add("settings.csv", "plan_start_date is required")

    # item_location.csv
    onhand, genesis, seen = {}, set(), {}
    for line_no, row in _read(inputs_dir / "item_location.csv", check):
        where = f"item_location.csv line {line_no}"
        key = (check.text(where, row, "item"), check.text(where, row, "location"))
        flag = row["genesis"].lower()
        if flag not in ("true", "false"):
            check.add(where, f"genesis must be TRUE or FALSE, got {row['genesis']!r}")
        qty = check.whole_number(where, row, "onhand_qty", 0, blank_as=0)
        if key in seen:
            check.add(where, f"{key[0]} at {key[1]} is already listed on line {seen[key]}")
            continue
        seen[key] = line_no
        if qty:
            onhand[key] = qty
        if flag == "true":
            genesis.add(key)

    seen_item_locations = set(seen)

    # lanes.csv (optional: without it, each location only uses its own stock and production)
    lanes, seen = [], {}
    lanes_path = inputs_dir / "lanes.csv"
    for line_no, row in (_read(lanes_path, check) if lanes_path.is_file() else []):
        where = f"lanes.csv line {line_no}"
        item = check.text(where, row, "item")
        src = check.text(where, row, "from_location")
        dst = check.text(where, row, "to_location")
        lead = check.whole_number(where, row, "lead_time_days", 0)
        priority = check.whole_number(where, row, "priority", 1, blank_as=1)
        key = (item, src, dst)
        if src and src == dst:
            check.add(where, "from_location and to_location are the same")
        elif key in seen:
            check.add(where, f"lane {src} -> {dst} for {item} is already listed on line {seen[key]}")
        else:
            seen[key] = line_no
            lanes.append(Lane(item, src, dst, lead, priority, line_no))

    # demand.csv
    demand = []
    for line_no, row in _read(inputs_dir / "demand.csv", check):
        where = f"demand.csv line {line_no}"
        demand.append(
            Demand(
                demand_id=f"D{line_no:04d}",
                item=check.text(where, row, "item"),
                location=check.text(where, row, "location"),
                need_date=check.a_date(where, row, "need_date"),
                qty=check.whole_number(where, row, "demand_qty", 1),
            )
        )

    # capacity.csv and item_resource.csv (optional, but each needs the other)
    capacity, resources = {}, {}
    capacity_path = inputs_dir / "capacity.csv"
    mapping_path = inputs_dir / "item_resource.csv"
    if capacity_path.is_file() != mapping_path.is_file():
        have, need = ("capacity.csv", "item_resource.csv") if capacity_path.is_file() else (
            "item_resource.csv", "capacity.csv")
        check.add(have, f"needs {need} too, to know which items use which resources")
    elif capacity_path.is_file():
        for line_no, row in _read(capacity_path, check):
            where = f"capacity.csv line {line_no}"
            resource = check.text(where, row, "resource")
            day = check.a_date(where, row, "date")
            qty = check.number(where, row, "capacity_qty", 0)
            if day in capacity.get(resource, {}):
                check.add(where, f"capacity for {resource} on {day} is listed twice")
            elif resource and day and qty is not None:
                capacity.setdefault(resource, {})[day] = qty

        seen = {}
        for line_no, row in _read(mapping_path, check):
            where = f"item_resource.csv line {line_no}"
            key = (check.text(where, row, "item"), check.text(where, row, "location"))
            resource = check.text(where, row, "resource")
            usage = check.number(where, row, "usage_qty", 0, blank_as=Decimal(1), above=True)
            priority = check.whole_number(where, row, "priority", 1, blank_as=1)
            if key[0] and key[1] and key not in genesis:
                check.add(where, f"{key[1]} isn't a genesis location for {key[0]} in item_location.csv")
            elif resource and resource not in capacity:
                check.add(where, f"resource {resource!r} has no capacity in capacity.csv")
            elif (key, resource) in seen:
                check.add(where, f"{key[0]} at {key[1]} on {resource} is already listed on line {seen[key, resource]}")
            elif resource:
                seen[key, resource] = line_no
                resources.setdefault(key, []).append(ResourceUse(resource, usage, priority, line_no))
        for key in resources:
            resources[key].sort(key=lambda use: (use.priority, use.resource, use.line))

    # wos.csv (optional): weeks-of-supply targets
    wos = {}
    wos_path = inputs_dir / "wos.csv"
    if wos_path.is_file():
        for line_no, row in _read(wos_path, check):
            where = f"wos.csv line {line_no}"
            key = (check.text(where, row, "item"), check.text(where, row, "location"))
            day = check.a_date(where, row, "date")
            weeks = check.whole_number(where, row, "wos", 0)
            if key[0] and key[1] and key not in seen_item_locations:
                check.add(where, f"{key[0]} at {key[1]} isn't listed in item_location.csv")
            elif day in wos.get(key, {}):
                check.add(where, f"a target for {key[0]} at {key[1]} on {day} is already listed")
            elif day and weeks is not None:
                wos.setdefault(key, {})[day] = weeks

    if check.problems:
        raise InputError(check.problems)
    return Inputs(plan_start_date, demand, onhand, genesis, lanes, capacity, resources, wos,
                  seen_item_locations)
