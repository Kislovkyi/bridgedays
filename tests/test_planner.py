import random
from datetime import date, timedelta
from itertools import combinations, pairwise

import pytest

from bridgedays import Person, best_plan, best_plan_together, best_plans, different_plans, public_holidays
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


def test_half_days_leave_enough_for_another_break():
    eves = [date(2027, 12, 24), date(2027, 12, 31)]
    december = [date(2027, 1, 1) + timedelta(i) for i in range(351)]

    # Christmas Eve and New Year's Eve are Fridays, and four working days are between them
    [whole] = best_plan(2027, SAXONY, leave=5, busy=december)
    [half] = best_plan(2027, SAXONY, leave=5, busy=december, half=eves)

    assert (whole.days, whole.cost) == (9, 5)
    assert (half.first, half.last) == (date(2027, 12, 24), date(2028, 1, 2))
    assert (half.days, half.cost, half.half) == (10, 5, tuple(eves))


@pytest.mark.parametrize("at_least", [4, 9, 16])
def test_days_that_cost_less_never_mean_less_time_off(at_least):
    # 24 and 31 December 2027 are Fridays
    eves = {date(2027, 12, 24), date(2027, 12, 31)}
    whole, half, free = (
        [sum(b.days for b in plan) for plan in plans]
        for plans in (
            best_plans(2027, SAXONY, 40, at_least),
            best_plans(2027, SAXONY, 40, at_least, half=eves),
            best_plans(2027, set(SAXONY) | eves, 40, at_least),
        )
    )

    assert all(a <= b <= c for a, b, c in zip(whole, half, free, strict=True))
    assert whole[30] < half[30] < free[30] or at_least != 9


def test_half_days_on_a_day_off_change_nothing():
    # 24 and 31 December 2033 are Saturdays
    holidays = public_holidays(2033, "SN")
    half = [date(2033, 12, 24), date(2033, 12, 31), date(2033, 12, 25)]

    assert best_plan(2033, holidays, leave=20, half=half) == best_plan(2033, holidays, leave=20)


def test_half_a_day_of_leave_can_be_enough():
    eve = [date(2027, 12, 24)]
    busy = [date(2027, 1, 1) + timedelta(i) for i in range(351)]

    assert best_plan(2027, SAXONY, leave=0, at_least=4, busy=busy, half=eve) == []
    [christmas] = best_plan(2027, SAXONY, leave=0.5, at_least=3, busy=busy, half=eve)
    assert (christmas.days, christmas.cost) == (3, 0.5)
    # half a day more buys nothing, because the days around it cost a whole one
    assert best_plan(2027, SAXONY, leave=1, at_least=3, busy=busy, half=eve) == [christmas]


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


@pytest.mark.parametrize("seed", range(150))
def test_finds_what_trying_everything_finds_with_half_days(seed):
    """The same with three weeks, some of whose days cost half, for every number of half days up to two days."""
    pick = random.Random(1000 + seed)
    year, state, at_least = pick.randint(2023, 2040), pick.choice(list(STATES)), pick.choice([3, 4, 5, 7, 9])
    holidays = public_holidays(year, state)
    calendar = [date(year, 1, 1) + timedelta(i) for i in range(-10, 376)]
    window = calendar[(start := pick.randrange(0, 365)) : start + 21]
    busy = set(calendar) - set(window)
    free = {d for d in calendar if d.weekday() >= 5 or d in holidays or (d.month, d.day) == (1, 1)}
    working = [day for day in window if day.year == year and day not in free]
    half = set(pick.sample(working, min(len(working), pick.randint(1, 3))))
    inside = [d for d in calendar if d.year == year or touches(d, year, free)]

    def cost(leave):
        return sum(0.5 if day in half else 1 for day in leave)

    choices = [leave for n in range(5) for c in combinations(working, n) if cost(leave := frozenset(c)) <= 2]
    results = [(cost(leave), days_in_breaks(inside, free - busy, leave, at_least)) for leave in choices]
    plan = []
    for budget in (0, 0.5, 1, 1.5, 2):
        with_less = plan
        plan = best_plan(year, holidays, budget, at_least, busy, half)
        most = max(off for spent, off in results if spent <= budget)
        assert sum(b.days for b in plan) == most
        assert sum(b.cost for b in plan) <= budget
        # leave that does not lead to more time off or longer breaks is not spent
        if most == sum(b.days for b in with_less) and len(plan) == len(with_less):
            assert sum(b.cost for b in plan) == sum(b.cost for b in with_less)


@pytest.mark.parametrize("seed", range(300))
def test_finds_what_trying_everything_finds_for_two(seed):
    """Two states, two amounts of leave, half days that not both have: every set of days off together is tried."""
    pick = random.Random(2000 + seed)
    year, at_least = pick.randint(2023, 2040), pick.choice([3, 4, 5, 7, 9])
    states = pick.choices(list(STATES), k=2)
    holidays = [set(public_holidays(year, state)) for state in states]
    calendar = [date(year, 1, 1) + timedelta(i) for i in range(-10, 376)]
    # near a holiday that only one of them has, if there is one, because that is where the two differ
    alone = sorted(day for day in holidays[0] ^ holidays[1] if day.weekday() < 5)
    around = calendar.index(pick.choice(alone)) - pick.randrange(21) if alone else pick.randrange(0, 365)
    window = calendar[max(0, around) :][:21]
    busy = set(calendar) - set(window)

    free = {d for d in calendar if d.weekday() >= 5 or d in holidays[0] & holidays[1] or (d.month, d.day) == (1, 1)}
    working = [day for day in window if day.year == year and day not in free]
    half = [set(pick.sample(working, min(len(working), pick.randint(0, 2)))) for _ in states]
    leave = [pick.choice([1, 1.5, 2, 3, 3.5, 4]) for _ in states]
    inside = [d for d in window if d.year == year or touches(d, year, free)]

    def can_pay(taken):
        """Whether both have enough leave if all of these days are off for both."""
        return all(
            sum(0 if day in h else 0.5 if day in cheap else 1 for day in taken) <= has
            for h, cheap, has in zip(holidays, half, leave, strict=True)
        )

    everything = 0
    for n in range(len(working) + 1):
        sets = [taken for c in combinations(working, n) if can_pay(taken := frozenset(c))]
        if not sets:
            break  # if nobody can pay for n days, nobody can pay for more
        everything = max(everything, *(days_in_breaks(inside, free - busy, taken, at_least) for taken in sets))
    people = [Person(*person) for person in zip(holidays, leave, half, strict=True)]
    plans = best_plan_together(year, *people, at_least, busy)

    assert sum(b.days for b in plans[0]) == everything
    assert [(b.first, b.last) for b in plans[0]] == [(b.first, b.last) for b in plans[1]]
    for plan, person in zip(plans, people, strict=True):
        assert sum(b.cost for b in plan) <= person.leave
        assert not any(day in person.holidays or day in free for b in plan for day in b.leave)


@pytest.mark.parametrize("seed", range(150))
def test_finds_what_trying_everything_finds_when_half_of_it_is_new(seed):
    """Three plans for five weeks, two or three of whose days of leave have to be new: every combination is tried."""
    pick = random.Random(3000 + seed)
    year, state, at_least = pick.randint(2023, 2040), pick.choice(list(STATES)), pick.choice([3, 4, 5, 7, 9])
    leave = pick.choice([1, 2, 3])
    holidays = public_holidays(year, state)
    calendar = [date(year, 1, 1) + timedelta(i) for i in range(-10, 376)]
    window = calendar[(start := pick.randrange(0, 351)) : start + 35]
    busy = set(calendar) - set(window)
    free = {d for d in calendar if d.weekday() >= 5 or d in holidays or (d.month, d.day) == (1, 1)}
    working = [day for day in window if day.year == year and day not in free]
    inside = [d for d in calendar if d.year == year or touches(d, year, free)]
    results = {
        taken: days_in_breaks(inside, free - busy, taken, at_least)
        for n in range(leave + 1)
        for taken in map(frozenset, combinations(working, n))
    }

    plans = different_plans(year, holidays, leave, 3, at_least, busy)

    used = set()
    for plan in plans:
        most = max(off for taken, off in results.items() if len(taken & used) <= leave // 2)
        assert sum(b.days for b in plan) == most
        days = {day for b in plan for day in b.leave}
        assert len(days) <= leave
        assert len(days & used) <= leave // 2
        used |= days
    if len(plans) < 3:
        assert not any(off for taken, off in results.items() if len(taken & used) <= leave // 2)


@pytest.mark.parametrize("state", STATES)
def test_other_plans_are_different_and_nearly_as_good(state):
    """What the README says about 30 days of leave, for the whole year and every state."""
    plans = different_plans(2027, public_holidays(2027, state), 30, 3)
    days = [{day for b in plan for day in b.leave} for plan in plans]
    off = [sum(b.days for b in plan) for plan in plans]

    assert len(days[1] & days[0]) <= 15
    assert len(days[2] & (days[0] | days[1])) <= 15
    assert off == sorted(off, reverse=True)
    assert off[0] - off[1] <= 2
    assert off[0] - off[2] <= 3


def test_half_days_in_different_plans():
    eves = [date(2027, 12, 24), date(2027, 12, 31)]

    plans = different_plans(2027, SAXONY, 27.5, 3, half=eves)

    assert plans[0] == best_plan(2027, SAXONY, 27.5, half=eves)
    assert len(plans) == 3
    assert all(sum(b.cost for b in plan) <= 27.5 for plan in plans)


def test_two_people_get_more_days_together_when_they_plan_together():
    """The numbers in the README."""
    bavaria, berlin = (Person(public_holidays(2027, state), 30) for state in ("BY", "BE"))

    def off(plan):
        return {b.first + timedelta(i) for b in plan for i in range(b.days)}

    alone = [off(best_plan(2027, person.holidays, person.leave)) for person in (bavaria, berlin)]
    plan, _ = best_plan_together(2027, bavaria, berlin)

    assert [len(days) for days in alone] == [65, 62]
    assert len(alone[0] & alone[1]) == 40
    assert len(off(plan)) == 62


@pytest.mark.parametrize("state", STATES)
def test_two_people_in_the_same_state_plan_like_one(state):
    person = Person(public_holidays(2027, state), 27)

    assert best_plan_together(2027, person, person) == (best_plan(2027, person.holidays, 27),) * 2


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
