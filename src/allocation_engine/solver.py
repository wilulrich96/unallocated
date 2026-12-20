"""The allocation solver.

Demand is filled one line at a time, in a fixed order: need date, then item, location
and line number. For each line the solver looks for units in this order:

1. Stock on hand at the demand location.
2. New production, if the location is a genesis location for the item.
3. Each lane into the location, lowest `priority` first (ties: shortest lead time,
   then from_location, then line number). The upstream location is searched the same
   way, so the search walks up the network one level at a time.

Units are planned to arrive just in time. If they can't be ready in time they still
ship, as early as possible, and the demand is marked late. Nothing depends on dict or
set ordering, so the same inputs always give the same plan.
"""

from dataclasses import dataclass, field
from datetime import timedelta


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
    hops: list = field(default_factory=list)


@dataclass
class Result:
    inputs: object
    pieces: dict  # demand_id -> [Piece]
    production: dict  # (item, location) -> {date: units made}


class _Solver:
    def __init__(self, inputs):
        self.inputs = inputs
        self.start = inputs.plan_start_date
        self.onhand = dict(inputs.onhand)
        # remaining capacity, oldest date first; missing key = unlimited
        self.capacity = {
            key: dict(sorted(days.items())) for key, days in inputs.capacity.items()
        }
        self.production = {}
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
            if key not in self.capacity:  # unlimited: make it just in time
                day = max(need_by, self.start)
                self.make(item, location, day, qty)
                pieces.append(Piece(qty, day, location, "production", day))
                qty = 0
            else:
                days = [d for d in self.capacity[key] if d >= self.start]
                on_time = [d for d in reversed(days) if d <= need_by]  # latest first
                late = [d for d in days if d > need_by]  # earliest first
                for day in on_time + late:
                    take = min(qty, self.capacity[key][day])
                    if take:
                        self.capacity[key][day] -= take
                        self.make(item, location, day, take)
                        pieces.append(Piece(take, day, location, "production", day))
                        qty -= take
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
    return Result(inputs, pieces, solver.production)
