import random
from datetime import date, timedelta
from itertools import combinations, pairwise

import pytest

from bridgedays import best_plan, best_plans, public_holidays
from bridgedays.holidays import STATES

SAXONY = public_holidays(2027, "SN")


def test_easter_takes_four_days_for_ten():
    [easter] = best_plan(2027, SAXONY, leave=4)

    # the week before Easter or the week after, both are equally good
    assert (easter.first, easter.last) in {
        (date(2027, 3, 20), date(2027, 3, 29)),
        (date(2027, 3, 26), date(2027, 4, 4)),
    }
    assert (easter.days, len(easter.leave)) == (10, 4)


def test_one_day_after_easter_makes_five():
    [easter] = best_plan(2027, SAXONY, leave=1, at_least=4)

    assert (easter.first, easter.days, easter.leave) == (date(2027, 3, 26), 5, (date(2027, 3, 30),))


def test_never_spends_more_than_there_is_and_keeps_the_minimum():
    for leave, plan in enumerate(best_plans(2027, SAXONY, 30, at_least=9)):
        assert sum(len(b.leave) for b in plan) <= leave
        assert all(b.days >= 9 for b in plan)


def test_leaves_a_working_day_between_two_breaks():
    plan = best_plan(2027, SAXONY, leave=30, at_least=4)

    for before, after in pairwise(plan):
        assert (after.first - before.last).days >= 2


def test_every_day_of_leave_is_a_working_day():
    for b in best_plan(2027, SAXONY, leave=30):
        assert all(day.weekday() < 5 and day not in SAXONY for day in b.leave)


def test_more_leave_never_means_less_time_off():
    off = [sum(b.days for b in plan) for plan in best_plans(2027, SAXONY, 40)]

    assert off == sorted(off)


def test_a_break_in_december_runs_into_the_new_year():
    # everything else is busy, 31 December 2027 is a Friday
    busy = [date(2027, 1, 1) + timedelta(i) for i in range(355)]

    [christmas] = best_plan(2027, SAXONY, leave=5, busy=busy)

    assert (christmas.first, christmas.last) == (date(2027, 12, 25), date(2028, 1, 2))


def test_stays_away_from_busy_days():
    easter = [date(2027, 3, 22) + timedelta(i) for i in range(12)]

    plan = best_plan(2027, SAXONY, leave=10, busy=easter)

    assert plan
    assert not any(b.first <= day <= b.last for b in plan for day in easter)


def test_a_break_can_begin_right_after_a_busy_weekend():
    # only the week from 7 to 13 June is left, and the weekend before it is busy
    year = [date(2027, 1, 1) + timedelta(i) for i in range(365)]
    busy = [day for day in year if not date(2027, 6, 7) <= day <= date(2027, 6, 13)]

    [june] = best_plan(2027, SAXONY, leave=5, at_least=7, busy=busy)

    assert (june.first, june.last) == (date(2027, 6, 7), date(2027, 6, 13))


def days_in_breaks(days, off, leave, at_least):
    """The same goal as in the planner, written down again without any cleverness."""
    total, piece = 0, []
    for day in [*days, None]:
        if day in leave or day in off:
            piece.append(day)
            continue
        if len(piece) >= at_least and not leave.isdisjoint(piece):
            total += len(piece)
        piece = []
    return total


@pytest.mark.parametrize("seed", range(150))
def test_finds_what_trying_everything_finds(seed):
    """Any state, any year, any five weeks with busy days in them: every combination is tried."""
    pick = random.Random(seed)
    year, state, at_least = pick.randint(2023, 2040), pick.choice(list(STATES)), pick.choice([3, 4, 5, 7, 9, 10])
    holidays = public_holidays(year, state)
    calendar = [date(year, 1, 1) + timedelta(i) for i in range(-10, 376)]
    window = calendar[(start := pick.randrange(0, 351)) : start + 35]
    busy = {day for day in calendar if day not in window}
    for _ in range(pick.randint(0, 3)):
        first = pick.randrange(35)
        busy.update(window[first : first + pick.randint(1, 5)])

    free = {d for d in calendar if d.weekday() >= 5 or d in holidays or (d.month, d.day) == (1, 1)}
    working = [day for day in window if day.year == year and day not in free | busy]
    # only the free days that touch the year belong to it
    inside = [d for d in calendar if d.year == year or touches(d, year, free)]

    plans = best_plans(year, holidays, 3, at_least, busy)
    for k in range(4):
        choices = (frozenset(c) for n in range(k + 1) for c in combinations(working, n))
        everything = max(days_in_breaks(inside, free - busy, leave, at_least) for leave in choices)
        assert sum(b.days for b in plans[k]) == everything


def touches(day, year, free):
    """Whether only free days are between this one and the year."""
    step = timedelta(1 if day.year < year else -1)
    while day.year != year:
        if day not in free:
            return False
        day += step
    return True


@pytest.mark.parametrize("state", STATES)
def test_finds_the_best_day_of_the_whole_year(state):
    holidays = public_holidays(2027, state)
    calendar = [date(2027, 1, 1) + timedelta(i) for i in range(-10, 376)]
    free = {d for d in calendar if d.weekday() >= 5 or d in holidays or (d.month, d.day) == (1, 1)}
    inside = [d for d in calendar if d.year == 2027 or touches(d, 2027, free)]
    everything = max(days_in_breaks(inside, free, {day}, 4) for day in inside if day not in free)
    assert sum(b.days for b in best_plan(2027, holidays, 1, at_least=4)) == everything
