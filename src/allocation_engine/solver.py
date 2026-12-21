"""The allocation solver.

Demand is filled one line at a time, in a fixed order: need date, then item, location
and line number. For each line the solver looks for units in this order:

1. Stock on hand at the demand location.
2. New production, if the location is a genesis location for the item. Without an
   item_resource.csv row, production is unlimited and just in time. Otherwise each
   resource is tried in priority order, first on days that are on time (latest first),
   then on late days (earliest first). Each unit made uses usage_qty of the resource.
3. Each lane into the location, lowest `priority` first (ties: shortest lead time,
   then from_location, then line number). The upstream location is searched the same
   way, so the search walks up the network one level at a time.

A constrained run can turn off building late (allow_late=False). Production on a
resource then only uses capacity on or before the need date, so demand that can't be
built in time is unfilled instead of late. Unlimited production isn't affected.

In an unconstrained run, capacity never holds production back: units on a resource are
made just in time, like unlimited production, and the capacity they use is booked to
their top-priority resource on its latest capacity date on or before the production
day. Used capacity can then exceed what's available, which shows how much the plan
really needs.

Weeks-of-supply targets (wos.csv) are planned in two passes. The first pass plans demand
only, unconstrained, just to find the route each unit takes. Each target is then turned
into a quantity from need dates: the forward demand that needs to leave the location (or
is needed there) in the `wos` weeks after the target's week. A unit needs to leave a
location on its need date less the lead times still ahead of it. Demand already past due
at the plan start isn't counted, because stock on hand nets it out. The second pass plans those quantities like demand, with demand_id "WOS": each WOS line is
the rise in the target since the last one, and it's planned after real demand due the
same day. When a target falls, the stock held above it is released at that location on
that date, and later demand can use it.

Units are planned to arrive just in time. If they can't be ready in time they still
ship, as early as possible, and the demand is marked late. Nothing depends on dict or
set ordering, so the same inputs always give the same plan.
"""

from dataclasses import dataclass, field
from datetime import timedelta

from .inputs import Demand

WOS_ID = "WOS"
from decimal import ROUND_FLOOR


@dataclass(frozen=True)
class Hop:
    """Units moving along one lane."""

    from_location: str
    to_location: str
    ship_date: object
    arrival_date: object
    lead_time_days: int


@dataclass
class Piece:
    """Some units for a demand line, and the path they took to get there."""

    qty: int
    ready_date: object  # when the units are available at the current location
    supply_location: str
    supply_type: str  # "on hand" or "production"
    supply_date: object
    resource: str = ""  # the resource used, for production on a limited resource
    hops: list = field(default_factory=list)


@dataclass(frozen=True)
class WosTarget:
    item: str
    location: str
    date: object
    wos: int
    target_qty: int  # units the target date's stock has to cover


@dataclass
class WosPlan:
    """What happened to one target in the second pass."""

    target: WosTarget
    wos_demand_qty: int  # the WOS line planned on this date (0 if the target didn't rise)
    released_qty: int  # stock above a lower target, freed for other demand
    planned_qty: int  # WOS units planned to be held after this date, arrived or not
    held_qty: int  # of those, units already at the location on this date


@dataclass
class Result:
    inputs: object
    pieces: dict  # line key -> [Piece]; the key is the demand_id, or "WOS:<n>" for WOS lines
    production: dict  # (item, location) -> {date: units made}
    resource_used: dict  # resource -> {date: capacity used}
    unconstrained: bool = False
    allow_late: bool = True
    lines: list = field(default_factory=list)  # [(line key, Demand)] in planning order
    wos: list = field(default_factory=list)  # [WosPlan]


class _Solver:
    def __init__(self, inputs, unconstrained=False, allow_late=True):
        self.inputs = inputs
        self.unconstrained = unconstrained
        self.allow_late = allow_late
        self.start = inputs.plan_start_date
        self.onhand = dict(inputs.onhand)
        self.lots = {}  # (item, location) -> [[date, units]]: WOS stock released on a date
        # remaining capacity per resource, oldest date first
        self.capacity = {
            resource: dict(sorted(days.items())) for resource, days in inputs.capacity.items()
        }
        self.production = {}
        self.resource_used = {}
        self.inbound = {}
        for lane in sorted(
            inputs.lanes,
            key=lambda l: (l.priority, l.lead_time_days, l.from_location, l.line),
        ):
            self.inbound.setdefault((lane.item, lane.to_location), []).append(lane)

    def book(self, resource, day, amount):
        spent = self.resource_used.setdefault(resource, {})
        spent[day] = spent.get(day, 0) + amount

    def bucket(self, resource, day):
        """The capacity date production on `day` counts against (unconstrained runs)."""
        usable = [d for d in self.capacity[resource] if d >= self.start]
        before = [d for d in usable if d <= day]
        if before:
            return before[-1]
        return usable[0] if usable else day

    def make(self, item, location, day, qty):
        made = self.production.setdefault((item, location), {})
        made[day] = made.get(day, 0) + qty

    def source(self, item, location, qty, need_by, visited):
        """Find up to `qty` units of `item` available at `location` by `need_by`."""
        pieces = []
        key = (item, location)

        # 1. Stock at this location
        take = min(qty, self.onhand.get(key, 0))
        if take:
            self.onhand[key] -= take
            pieces.append(Piece(take, self.start, location, "on hand", self.start))
            qty -= take

        # 1b. Stock released by a falling WOS target, oldest first, if released in time
        for lot in self.lots.get(key, []):
            if not qty:
                break
            take = min(qty, lot[1]) if lot[0] <= need_by else 0
            if take:
                lot[1] -= take
                pieces.append(Piece(take, lot[0], location, "WOS stock", lot[0]))
                qty -= take

        # 2. Production at a genesis location
        if qty and key in self.inputs.genesis:
            uses = self.inputs.resources.get(key)
            if uses and self.unconstrained:  # make it just in time, but record the capacity used
                day = max(need_by, self.start)
                use = uses[0]
                self.book(use.resource, self.bucket(use.resource, day), qty * use.usage_qty)
                self.make(item, location, day, qty)
                pieces.append(Piece(qty, day, location, "production", day, use.resource))
                qty = 0
            elif not uses:  # unlimited: make it just in time
                day = max(need_by, self.start)
                self.make(item, location, day, qty)
                pieces.append(Piece(qty, day, location, "production", day))
                qty = 0
            else:
                # On-time days on every resource before any late day, so a lower-priority
                # resource that's on time beats a higher-priority one that's late
                for late in (False, True) if self.allow_late else (False,):
                    for use in uses:
                        days = [d for d in self.capacity[use.resource] if d >= self.start]
                        days = [d for d in days if d > need_by] if late else [
                            d for d in reversed(days) if d <= need_by]
                        for day in days:
                            fits = (self.capacity[use.resource][day] / use.usage_qty).to_integral_value(ROUND_FLOOR)
                            take = min(qty, int(fits))
                            if take:
                                used = take * use.usage_qty
                                self.capacity[use.resource][day] -= used
                                self.book(use.resource, day, used)
                                self.make(item, location, day, take)
                                pieces.append(Piece(take, day, location, "production", day, use.resource))
                                qty -= take
                            if not qty:
                                break
                        if not qty:
                            break
                    if not qty:
                        break

        # 3. Upstream, one lane at a time in priority order
        for lane in self.inbound.get(key, []):
            if not qty:
                break
            if lane.from_location in visited:
                continue  # never loop back through a location already on this path
            ship_by = need_by - timedelta(days=lane.lead_time_days)
            upstream = self.source(item, lane.from_location, qty, ship_by, visited | {location})
            for piece in upstream:
                ship = max(piece.ready_date, ship_by)
                arrive = ship + timedelta(days=lane.lead_time_days)
                piece.hops.append(
                    Hop(lane.from_location, location, ship, arrive, lane.lead_time_days)
                )
                piece.ready_date = arrive
                pieces.append(piece)
                qty -= piece.qty

        return pieces


def wos_targets(result):
    """Turn wos.csv into quantities from need dates.

    `result` is a demand-only plan, used only for the route each unit takes. Along that
    route, a unit needs to leave each location on its need date less the lead times of
    the hops still ahead, and is needed at the demand location on its need date.

    A target on date D covers the `wos` weeks after D's week: needs on or after D + 7 days
    and before D + 7 * (wos + 1) days. Demand due before the plan start is left out: it's
    backlog, and stock on hand is used for it first.
    """
    start = result.inputs.plan_start_date
    needs = {}  # (item, location) -> [(date the units need to leave or be there, units)]
    for line_key, demand in result.lines:
        if demand.need_date < start:
            continue
        for piece in result.pieces[line_key]:
            leave = demand.need_date
            needs.setdefault((demand.item, demand.location), []).append((leave, piece.qty))
            for hop in reversed(piece.hops):  # walk back up the route from the demand
                leave -= timedelta(days=hop.lead_time_days)
                needs.setdefault((demand.item, hop.from_location), []).append((leave, piece.qty))
    targets = []
    for key in sorted(result.inputs.wos):
        flows = needs.get(key, [])
        for day, weeks in sorted(result.inputs.wos[key].items()):
            first, end = day + timedelta(weeks=1), day + timedelta(weeks=weeks + 1)
            qty = sum(units for when, units in flows if first <= when < end)
            targets.append(WosTarget(key[0], key[1], day, weeks, qty))
    return targets


def _plan(inputs, unconstrained, allow_late, targets):
    solver = _Solver(inputs, unconstrained, allow_late)
    events = [((d.need_date, 0, d.item, d.location, d.demand_id), d) for d in inputs.demand]
    events += [((t.date, 1, t.item, t.location, ""), t) for t in targets]
    pieces, lines, plans = {}, [], []
    requested = {}  # (item, location) -> target level asked for
    held = {}  # (item, location) -> [[ready date, units]] WOS stock held, earliest first
    for _, event in sorted(events, key=lambda e: e[0]):
        if isinstance(event, Demand):
            pieces[event.demand_id] = solver.source(
                event.item, event.location, event.qty, event.need_date, frozenset()
            )
            lines.append((event.demand_id, event))
            continue
        key = (event.item, event.location)
        rise = event.target_qty - requested.get(key, 0)
        requested[key] = event.target_qty
        released = 0
        if rise > 0:
            line_key = f"{WOS_ID}:{len(lines) + 1}"
            line = Demand(WOS_ID, event.item, event.location, event.date, rise)
            got = solver.source(event.item, event.location, rise, event.date, frozenset())
            pieces[line_key] = got
            lines.append((line_key, line))
            units = held.setdefault(key, [])
            units.extend([p.ready_date, p.qty] for p in got)
            units.sort(key=lambda u: u[0])
        else:
            # Release what's held above the target, earliest-ready first. Units that
            # haven't arrived yet are released on the day they arrive.
            excess = sum(u[1] for u in held.get(key, [])) - event.target_qty
            for unit in held.get(key, []):
                if excess <= 0:
                    break
                take = min(excess, unit[1])
                unit[1] -= take
                excess -= take
                released += take
                solver.lots.setdefault(key, []).append([max(event.date, unit[0]), take])
            if released:
                solver.lots[key].sort(key=lambda lot: lot[0])
                held[key] = [u for u in held[key] if u[1]]
        units = held.get(key, [])
        plans.append(WosPlan(event, max(rise, 0), released, sum(u[1] for u in units),
                             sum(u[1] for u in units if u[0] <= event.date)))
    return Result(inputs, pieces, solver.production, solver.resource_used, unconstrained,
                  allow_late, lines, plans)


def solve(inputs, unconstrained=False, allow_late=True):
    """Allocate every demand line, and any WOS targets, and return the plan.

    With unconstrained=True, capacity is recorded but doesn't limit production, and
    allow_late is ignored. With allow_late=False, a constrained run never uses capacity
    after a demand's need date.
    """
    allow_late = allow_late or unconstrained
    if not inputs.wos:
        return _plan(inputs, unconstrained, allow_late, [])
    # Routes for sizing come from an unconstrained demand-only plan, so every unit has one
    routes = _plan(inputs, True, True, [])
    return _plan(inputs, unconstrained, allow_late, wos_targets(routes))
