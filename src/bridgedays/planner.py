"""Where to put the days of leave.

Every day of leave adds exactly one day off, no matter where it goes. What a good plan changes
is how much time off comes in one piece. So this looks for breaks: stretches of days off with
leave in them that reach a length worth packing a bag for. The best plan is the one with the
most days in such breaks.
"""

from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

DAY = timedelta(1)
SATURDAY = 5


@dataclass(frozen=True)
class Person:
    holidays: Collection[date]
    leave: float
    half: Collection[date] = ()
    """Days that cost only half a day of leave."""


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
    [plan] = _search(year, [Person(holidays, leave, half)], at_least, busy)(leave)
    return plan


def best_plans(
    year: int,
    holidays: Collection[date],
    leave: int,
    at_least: int = 9,
    busy: Collection[date] = (),
    half: Collection[date] = (),
) -> list[list[Break]]:
    """The best plan for every number of days of leave from 0 up to the given one."""
    plans_for = _search(year, [Person(holidays, leave, half)], at_least, busy)
    return [plan for days in range(leave + 1) for plan in plans_for(days)]


def best_shared_plan(
    year: int, one: Person, other: Person, at_least: int = 9, busy: Collection[date] = ()
) -> tuple[list[Break], list[Break]]:
    """The plan with the most days in breaks on which two people are both off.

    Both get the same breaks, each with the days of leave that this person has to take for them.
    Where one has a holiday and the other does not, only the other needs leave.
    """
    plan, others = _search(year, [one, other], at_least, busy)(one.leave)
    return plan, others


def _search(
    year: int, people: Sequence[Person], at_least: int, busy: Collection[date]
) -> Callable[[float], list[list[Break]]]:
    """Solves the whole year at once and returns what tells the plan for any number of days up to the leave there is.

    This is a knapsack over a calendar. Going through the year from its end, `best[i][k]` is what
    can be reached from day i on with k days of leave: either day i is in no break, or a break
    starts there and the rest follows after it. Trying all combinations of 30 days of leave would
    mean about 10^39 of them, this takes a fraction of a second.

    Nothing better can exist. Whatever days somebody takes, the days off fall into pieces that
    begin and end next to a day that is not off. Look at the first piece that counts: the loop below
    tries exactly this start and end. At least one day that is not off comes after it, and from
    there on the best that is possible with the days of leave that are left is already known.

    With two people a day is off if both are off, and there are two numbers of days that can be left.
    Most days cost both the same, so what the second person has more than the first changes only at
    the few holidays that one of them has alone. This gap makes it `best[i][gap][k]`, with k for the
    first person. Somebody who plans alone is the first and the second person, and there is one gap.

    If some days cost only half a day, everything is counted in halves and k goes twice as far.
    """
    one, other = people[0], people[-1]
    busy = frozenset(busy)
    whole = 2 if one.half or other.half else 1
    budget, others_budget = int(one.leave * whole), int(other.leave * whole)

    days = _days_to_plan(year, frozenset(one.holidays) & frozenset(other.holidays))
    prices, others_prices = _prices(days, one, whole), _prices(days, other, whole)
    both = list(zip(prices, others_prices, strict=True))
    # a weekend in a busy time is not off, so a break can begin or end right next to it
    off_anyway = [price == (0, 0) and day not in busy for day, price in zip(days, both, strict=True)]
    count = len(days)

    first_gap = others_budget - budget
    changes = [mine - others for mine, others in both]
    gaps = range(first_gap + sum(c for c in changes if c < 0), first_gap + sum(c for c in changes if c > 0) + 1)

    # score is (days in breaks, -number of breaks, -leave): of two equal plans the one with fewer, longer
    # breaks wins, and then the one that leaves something over
    nothing = [[(0, 0, 0)] * (budget + 1) for _ in gaps]
    best = [nothing] * (count + 2)
    choice: list[list[list[tuple[int, int, int] | None]]] = [[[None] * (budget + 1) for _ in gaps] for _ in days]

    for start in range(count - 1, -1, -1):
        scores = [list(row) for row in best[start + 1]]
        # after a free day it would not be the start of a break but the middle of one
        if start == 0 or not off_anyway[start - 1]:
            cost = others_cost = 0
            for end in range(start, count):
                if days[end] in busy:
                    break
                cost += prices[end]
                others_cost += others_prices[end]
                if cost > budget or others_cost > others_budget:
                    break
                length = end - start + 1
                goes_on = end + 1 < count and off_anyway[end + 1]
                if goes_on or cost == others_cost == 0 or length < at_least:
                    continue
                for g, gap in enumerate(gaps):
                    if gap + cost - others_cost not in gaps:
                        continue
                    after = best[end + 2][g + cost - others_cost]
                    for k in range(max(cost, others_cost - gap), budget + 1):
                        off, breaks, spent = after[k - cost]
                        score = (off + length, breaks - 1, spent - cost - others_cost)
                        if score > scores[g][k]:
                            scores[g][k] = score
                            choice[start][g][k] = (end, cost, others_cost)
        best[start] = scores

    def follow(leave: float) -> list[list[Break]]:
        plans: list[list[Break]] = [[] for _ in people]
        i, k, g = 0, int(leave * whole), gaps.index(first_gap)
        while i < count:
            step = choice[i][g][k]
            if step is None:
                i += 1
                continue
            end, cost, others_cost = step
            for plan, person, price in zip(plans, people, (prices, others_prices), strict=False):
                taken = tuple(days[d] for d in range(i, end + 1) if price[d])
                plan.append(Break(days[i], days[end], taken, tuple(day for day in taken if day in person.half)))
            i, k, g = end + 2, k - cost, g + cost - others_cost
        return plans

    return follow


def _is_free(day: date, holidays: Collection[date]) -> bool:
    # 1 January is a holiday everywhere, also the one after the year in question
    return day.weekday() >= SATURDAY or day in holidays or (day.month, day.day) == (1, 1)


def _prices(days: list[date], person: Person, whole: int) -> list[int]:
    holidays, half = frozenset(person.holidays), frozenset(person.half)
    return [0 if _is_free(day, holidays) else 1 if day in half else whole for day in days]


def _days_to_plan(year: int, holidays: Collection[date]) -> list[date]:
    """The year and the days off that touch it, because a break in late December may run into January."""
    first, last = date(year, 1, 1), date(year, 12, 31)
    while _is_free(first - DAY, holidays):
        first -= DAY
    while _is_free(last + DAY, holidays):
        last += DAY
    return [first + DAY * i for i in range((last - first).days + 1)]
