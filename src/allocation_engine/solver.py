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

Units are planned to arrive just in time. If they can't be ready in time they still
ship, as early as possible, and the demand is marked late. Nothing depends on dict or
set ordering, so the same inputs always give the same plan.
"""

from dataclasses import dataclass, field
from datetime import timedelta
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


@dataclass
class Result:
    inputs: object
    pieces: dict  # demand_id -> [Piece]
    production: dict  # (item, location) -> {date: units made}
    resource_used: dict  # resource -> {date: capacity used}


class _Solver:
    def __init__(self, inputs):
        self.inputs = inputs
        self.start = inputs.plan_start_date
        self.onhand = dict(inputs.onhand)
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

        # 2. Production at a genesis location
        if qty and key in self.inputs.genesis:
            uses = self.inputs.resources.get(key)
            if not uses:  # unlimited: make it just in time
                day = max(need_by, self.start)
                self.make(item, location, day, qty)
                pieces.append(Piece(qty, day, location, "production", day))
                qty = 0
            else:
                # On-time days on every resource before any late day, so a lower-priority
                # resource that's on time beats a higher-priority one that's late
                for late in (False, True):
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
                                spent = self.resource_used.setdefault(use.resource, {})
                                spent[day] = spent.get(day, 0) + used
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


def solve(inputs):
    """Allocate every demand line and return the plan."""
    solver = _Solver(inputs)
    order = sorted(
        inputs.demand, key=lambda d: (d.need_date, d.item, d.location, d.demand_id)
    )
    pieces = {}
    for demand in order:
        pieces[demand.demand_id] = solver.source(
            demand.item, demand.location, demand.qty, demand.need_date, frozenset()
        )
    return Result(inputs, pieces, solver.production, solver.resource_used)
