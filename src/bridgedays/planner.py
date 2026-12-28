"""Where to put the days of leave.

Every day of leave adds exactly one day off, no matter where it goes. What a good plan changes
is how much time off comes in one piece. So this looks for breaks: stretches of days off with
leave in them that reach a length worth packing a bag for. The best plan is the one with the
most days in such breaks.
"""

from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import date, timedelta

DAY = timedelta(1)
SATURDAY = 5


@dataclass(frozen=True)
class Break:
    first: date
    last: date
    leave: tuple[date, ...]
    half: tuple[date, ...] = ()
    """Those of the days of leave that cost only half a day."""

    @property
    def days(self) -> int:
        return (self.last - self.first).days + 1

    @property
    def cost(self) -> float:
        return len(self.leave) - len(self.half) / 2


def best_plan(
    year: int,
    holidays: Collection[date],
    leave: float,
    at_least: int = 9,
    busy: Collection[date] = (),
    half: Collection[date] = (),
) -> list[Break]:
    """The plan with the most days in breaks for this many days of leave, which can end in a half.

    Days in `busy` can neither be taken off nor be part of a break. Days in `half` cost half a day of leave.
    """
    return _search(year, holidays, leave, at_least, busy, half)(leave)


def best_plans(
    year: int,
    holidays: Collection[date],
    leave: int,
    at_least: int = 9,
    busy: Collection[date] = (),
    half: Collection[date] = (),
) -> list[list[Break]]:
    """The best plan for every number of days of leave from 0 up to the given one."""
    plan_for = _search(year, holidays, leave, at_least, busy, half)
    return [plan_for(days) for days in range(leave + 1)]


def _search(
    year: int,
    holidays: Collection[date],
    leave: float,
    at_least: int,
    busy: Collection[date],
    half: Collection[date],
) -> Callable[[float], list[Break]]:
    """Solves the whole year at once and returns what tells the plan for any number of days up to `leave`.

    This is a knapsack over a calendar. Going through the year from its end, `best[i][k]` is what
    can be reached from day i on with k days of leave: either day i is in no break, or a break
    starts there and the rest follows after it. Trying all combinations of 30 days of leave would
    mean about 10^39 of them, this takes a fraction of a second.

    Nothing better can exist. Whatever days somebody takes, the days off fall into pieces that
    begin and end next to a day that is not off. Look at the first piece that counts: the loop below
    tries exactly this start and end. At least one day that is not off comes after it, and from
    there on the best that is possible with the days of leave that are left is already known.

    If some days cost only half a day, everything is counted in halves and k goes twice as far.
    """
    holidays, busy, half = frozenset(holidays), frozenset(busy), frozenset(half)
    whole = 2 if half else 1
    budget = int(leave * whole)

    def is_free(day: date) -> bool:
        # 1 January is a holiday everywhere, also the one after the year in question
        return day.weekday() >= SATURDAY or day in holidays or (day.month, day.day) == (1, 1)

    days = _days_to_plan(year, is_free)
    # a weekend in a busy time is not off, so a break can begin or end right next to it
    off_anyway = [is_free(day) and day not in busy for day in days]
    price = [0 if is_free(day) else 1 if day in half else whole for day in days]
    count = len(days)

    # score is (days in breaks, -number of breaks, -leave): of two equal plans the one with fewer, longer
    # breaks wins, and then the one that leaves something over
    nothing = [(0, 0, 0)] * (budget + 1)
    best = [nothing] * (count + 2)
    choice: list[list[tuple[int, int] | None]] = [[None] * (budget + 1) for _ in range(count)]

    for start in range(count - 1, -1, -1):
        scores = list(best[start + 1])
        # after a free day it would not be the start of a break but the middle of one
        if start == 0 or not off_anyway[start - 1]:
            cost = 0
            for end in range(start, count):
                if days[end] in busy:
                    break
                cost += price[end]
                if cost > budget:
                    break
                length = end - start + 1
                goes_on = end + 1 < count and off_anyway[end + 1]
                if goes_on or cost == 0 or length < at_least:
                    continue
                after = best[end + 2] if end + 2 < len(best) else nothing
                for k in range(cost, budget + 1):
                    off, breaks, spent = after[k - cost]
                    score = (off + length, breaks - 1, spent - cost)
                    if score > scores[k]:
                        scores[k] = score
                        choice[start][k] = (end, cost)
        best[start] = scores

    return lambda leave: _follow(days, price, half, choice, int(leave * whole))


def _follow(
    days: list[date], price: list[int], half: Collection[date], choice: list[list[tuple[int, int] | None]], k: int
) -> list[Break]:
    plan = []
    i = 0
    while i < len(days):
        step = choice[i][k]
        if step is None:
            i += 1
            continue
        end, cost = step
        leave = tuple(days[d] for d in range(i, end + 1) if price[d])
        plan.append(Break(days[i], days[end], leave, tuple(day for day in leave if day in half)))
        i, k = end + 2, k - cost
    return plan


def _days_to_plan(year: int, is_free: Callable[[date], bool]) -> list[date]:
    """The year and the days off that touch it, because a break in late December may run into January."""
    first, last = date(year, 1, 1), date(year, 12, 31)
    while is_free(first - DAY):
        first -= DAY
    while is_free(last + DAY):
        last += DAY
    return [first + DAY * i for i in range((last - first).days + 1)]
