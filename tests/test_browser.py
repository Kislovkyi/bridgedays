"""The page has a planner of its own, in JavaScript. It has to give the same plans as the one in Python."""

import json
import os
import random
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from bridgedays import Person, best_plan, best_plan_together, best_plans, public_holidays
from bridgedays.holidays import STATES

# without Node there is nothing to compare, but the checks on GitHub must not skip this by accident
pytestmark = pytest.mark.skipif(not shutil.which("node") and "CI" not in os.environ, reason="needs Node")


def number(day, year):
    return (day - date(year, 1, 1)).days


def case(year, people, at_least, busy=()):
    return {
        "year": year,
        "atLeast": at_least,
        "busy": [number(day, year) for day in busy],
        "people": [
            {
                "holidays": [number(day, year) for day in person.holidays],
                "leave": person.leave,
                "half": [number(day, year) for day in person.half],
            }
            for person in people
        ],
    }


def in_the_browser(cases):
    command = ["node", str(Path(__file__).with_name("plan.mjs"))]
    done = subprocess.run(command, input=json.dumps(cases), capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def spans(plan, year):
    return [[number(b.first, year), number(b.last, year)] for b in plan]


@pytest.mark.parametrize("eves", ["whole", "half", "free"])
def test_every_choice_on_the_page_gives_the_plan_of_the_terminal(eves):
    both = {date(2027, 12, 24), date(2027, 12, 31)}
    half = both if eves == "half" else set()
    cases, expected = [], []
    for state in STATES:
        free = set(public_holidays(2027, state)) | (both if eves == "free" else set())
        for at_least in (4, 9, 16):
            for leave, plan in enumerate(best_plans(2027, free, 40, at_least, half=half)):
                cases.append(case(2027, [Person(free, leave, half)], at_least))
                expected.append(spans(plan, 2027))

    assert len(cases) == 16 * 3 * 41
    assert in_the_browser(cases) == expected


def test_any_other_plan_is_the_same_too():
    """Any year, busy weeks, half days of leave, and for every second one somebody else who wants to come along."""
    pick = random.Random(1)
    cases, expected = [], []
    for number_of_case in range(300):
        year, at_least = pick.randint(2023, 2040), pick.randint(1, 20)
        days = [date(year, 1, 1) + timedelta(i) for i in range(366)]
        busy = set()
        for _ in range(pick.randint(0, 4)):
            first = pick.randrange(366)
            busy.update(days[first : first + pick.randint(1, 60)])
        people = [
            Person(
                set(public_holidays(year, pick.choice(list(STATES)))),
                pick.randint(0, 60) / 2,
                set(pick.sample(days, pick.choice([0, 0, 2, 5]))),
            )
            for _ in range(1 + number_of_case % 2)
        ]
        cases.append(case(year, people, at_least, busy))
        if len(people) == 1:
            [one] = people
            expected.append(spans(best_plan(year, one.holidays, one.leave, at_least, busy, one.half), year))
        else:
            expected.append(spans(best_plan_together(year, *people, at_least, busy)[0], year))

    plans = in_the_browser(cases)

    assert sum(map(bool, plans)) > 200
    assert plans == expected
