from datetime import date, timedelta
from itertools import combinations, pairwise

import pytest

from bridgedays import best_plan, best_plans, public_holidays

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


@pytest.mark.parametrize("at_least", [4, 5, 9])
def test_finds_what_trying_everything_finds(at_least):
    """Six weeks around Ascension Day and Whit Monday, small enough to try every combination."""
    first, last = date(2027, 4, 26), date(2027, 6, 6)
    window = [first + timedelta(i) for i in range((last - first).days + 1)]
    busy = [d for d in (date(2027, 1, 1) + timedelta(i) for i in range(365)) if d not in window]
    working = [d for d in window if d.weekday() < 5 and d not in SAXONY]

    def days_off(leave):
        taken, total, run = set(leave), 0, []
        for day in [*window, None]:
            if day and (day in taken or day not in working):
                run.append(day)
                continue
            if len(run) >= at_least and taken.intersection(run):
                total += len(run)
            run = []
        return total

    plans = best_plans(2027, SAXONY, 4, at_least, busy)
    for k in range(1, 5):
        everything = max(days_off(c) for n in range(k + 1) for c in combinations(working, n))
        assert sum(b.days for b in plans[k]) == everything
