"""Where to put the days of leave.

Every day of leave adds exactly one day off, no matter where it goes. What a good plan changes
is how much time off comes in one piece. So this looks for breaks: stretches of days off with
leave in them that reach a length worth packing a bag for. The best plan is the one with the
most days in such breaks.
"""

from collections.abc import Callable, Collection, Iterator, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from itertools import accumulate, product
from operator import add, sub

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


@dataclass(frozen=True)
class Person:
    holidays: Collection[date]
    leave: float
    """Can end in a half."""
    half: Collection[date] = ()
    """Days that cost half a day of leave."""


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
    plan_for = _search(year, [Person(holidays, leave, half)], at_least, busy)
    return [plan_for(days)[0] for days in range(leave + 1)]


def different_plans(
    year: int,
    holidays: Collection[date],
    leave: float,
    count: int,
    at_least: int = 9,
    busy: Collection[date] = (),
    half: Collection[date] = (),
) -> list[list[Break]]:
    """Up to `count` plans, the best one first, for those who have to agree with somebody.

    Without a rule the second best plan is the best one with a break that begins a week later. So a plan may
    take no more than half of the leave on days that are leave in the plans before it, and of all plans that
    keep to this it is the best.

    It is found like a plan for two. The other person is off all year, only the days that have been used before
    cost a day of leave, and there is half as much of it.
    """
    # a break can begin in the days off before the year and end in those after it
    days = {date(year, 1, 1) + DAY * i for i in range(-31, 397)}
    plans = [best_plan(year, holidays, leave, at_least, busy, half)]
    while plans[-1] and len(plans) < count:
        days.difference_update(day for b in plans[-1] for day in b.leave)
        plan, _ = best_plan_together(year, Person(holidays, leave, half), Person(days, leave // 2), at_least, busy)
        plans.append(plan)
    return [plan for plan in plans if plan]


def best_plan_together(
    year: int, one: Person, other: Person, at_least: int = 9, busy: Collection[date] = ()
) -> tuple[list[Break], list[Break]]:
    """The plan with the most days in breaks that two people have together.

    Both get the same breaks, each with the days of leave that this person needs for them. On a holiday
    that only one of them has, the other one takes leave.
    """
    mine, theirs = _search(year, [one, other], at_least, busy)(one.leave, other.leave)
    return mine, theirs


def _search(
    year: int, people: Sequence[Person], at_least: int, busy: Collection[date]
) -> Callable[..., list[list[Break]]]:
    """Solves the whole year at once and returns what tells the plan for the days of leave that people have.

    This is a knapsack over a calendar. Going through the year from its end, `best[i][k]` is what
    can be reached from day i on with k days of leave: either day i is in no break, or a break
    starts there and the rest follows after it. Trying all combinations of 30 days of leave would
    mean about 10^39 of them, this takes a fraction of a second.

    Nothing better can exist. Whatever days somebody takes, the days off fall into pieces that
    begin and end next to a day that is not off. Look at the first piece that counts: the loop below
    tries exactly this start and end. At least one day that is not off comes after it, and from
    there on the best that is possible with the days of leave that are left is already known.

    If some days cost only half a day, everything is counted in halves and k goes twice as far.

    With two people a day is off when it is off for both, and k stands for a pair: what the one has left
    and what the other has left. The rest stays the same, and so does the reason why nothing better exists.
    """
    busy = frozenset(busy)
    holidays, half = [frozenset(p.holidays) for p in people], [frozenset(p.half) for p in people]
    whole = 2 if any(half) else 1
    budgets = [int(p.leave * whole) for p in people]

    def is_free(day: date) -> bool:
        # 1 January is a holiday everywhere, also the one after the year in question
        return day.weekday() >= SATURDAY or all(day in h for h in holidays) or (day.month, day.day) == (1, 1)

    days = _days_to_plan(year, is_free)
    # a weekend in a busy time is not off, so a break can begin or end right next to it
    off_anyway = [is_free(day) and day not in busy for day in days]
    out_of_reach = max(budgets) + 1  # what a busy day costs: more than anybody has
    price = [
        tuple(
            out_of_reach if day in busy else 0 if is_free(day) or day in h else 1 if day in halves else whole
            for h, halves in zip(holidays, half, strict=True)
        )
        for day in days
    ]
    # what everything before a day costs, so that a break costs the difference between two of them
    paid = list(accumulate(price, lambda *both: tuple(map(add, *both)), initial=(0,) * len(people)))
    count = len(days)

    def place(amounts: Sequence[int]) -> int:
        """Where a pair is in the lists below. What is left minus a cost has the place of the difference."""
        at = 0
        for amount, budget in zip(amounts, budgets, strict=True):
            at = at * (budget + 1) + amount
        return at

    purses = {place(left): left for left in _purses(budgets, price)}

    @cache
    def pay(cost: tuple[int, ...]) -> tuple[int, int, list[int]]:
        """The place of a cost, its sum, and everybody's leave from which it can be paid."""
        enough = [k for k, left in purses.items() if all(c <= has for c, has in zip(cost, left, strict=True))]
        return place(cost), sum(cost), enough

    # score is (days in breaks, -number of breaks, -leave): of two equal plans the one with fewer, longer
    # breaks wins, and then the one that leaves something over
    size = place(budgets) + 1
    nothing = [(0, 0, 0)] * size
    best = [nothing] * (count + 2)
    choice: list[list[tuple[int, int] | None]] = [[None] * size for _ in range(count)]

    for start in range(count - 1, -1, -1):
        scores = list(best[start + 1])
        # after a free day it would not be the start of a break but the middle of one
        if start == 0 or not off_anyway[start - 1]:
            for end in range(start + max(at_least, 1) - 1, count):
                if end + 1 < count and off_anyway[end + 1]:
                    continue  # the break would go on
                spend, total, enough = pay(tuple(map(sub, paid[end + 1], paid[start])))
                if not enough:
                    break
                if total == 0:
                    continue
                length = end - start + 1
                after = best[end + 2] if end + 2 < len(best) else nothing
                for k in enough:
                    off, breaks, spent = after[k - spend]
                    score = (off + length, breaks - 1, spent - total)
                    if score > scores[k]:
                        scores[k] = score
                        choice[start][k] = (end, spend)
        best[start] = scores

    def plan_for(*leave: float) -> list[list[Break]]:
        spans = _follow(choice, place([int(amount * whole) for amount in leave]))
        plans = []
        for person, halves in enumerate(half):
            plan = []
            for start, end in spans:
                taken = tuple(days[d] for d in range(start, end + 1) if price[d][person])
                plan.append(Break(days[start], days[end], taken, tuple(day for day in taken if day in halves)))
            plans.append(plan)
        return plans

    return plan_for


def _purses(budgets: Sequence[int], price: Sequence[tuple[int, ...]]) -> Iterator[tuple[int, ...]]:
    """What people can have left at the same time.

    Two people nearly always spend the same. Only a day that costs them a different amount, like a
    holiday that one of them does not have, brings them apart, so most pairs can never happen.
    """
    first, last = [cost[0] for cost in price], [cost[-1] for cost in price]
    apart = [one - other for one, other in zip(first, last, strict=True)]
    least, most = sum(a for a in apart if a < 0), sum(a for a in apart if a > 0)
    for left in product(*(range(budget + 1) for budget in budgets)):
        if least <= (budgets[0] - left[0]) - (budgets[-1] - left[-1]) <= most:
            yield left


def _follow(choice: list[list[tuple[int, int] | None]], k: int) -> list[tuple[int, int]]:
    """The first and the last day of every break, for somebody who begins the year with k."""
    spans = []
    i = 0
    while i < len(choice):
        step = choice[i][k]
        if step is None:
            i += 1
            continue
        end, spend = step
        spans.append((i, end))
        i, k = end + 2, k - spend
    return spans


def _days_to_plan(year: int, is_free: Callable[[date], bool]) -> list[date]:
    """The year and the days off that touch it, because a break in late December may run into January."""
    first, last = date(year, 1, 1), date(year, 12, 31)
    while is_free(first - DAY):
        first -= DAY
    while is_free(last + DAY):
        last += DAY
    return [first + DAY * i for i in range((last - first).days + 1)]
