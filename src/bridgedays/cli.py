import argparse
import os
import sys
from calendar import isleap
from datetime import date, timedelta
from pathlib import Path

from .calendar import to_ics
from .holidays import FIRST_YEAR, STATES, Name, public_holidays
from .planner import Break, Person, best_plan, best_shared_plan
from .terminal import draw_year

CLOSED_PIPE = 141
"""What a shell reports for other programs that stop because nobody reads their output any more."""


def main(arguments: list[str] | None = None) -> int:
    try:
        status = _plan(arguments)
        sys.stdout.flush()  # the last lines wait in a buffer, and writing them can fail as well
        return status
    except BrokenPipeError:
        # Python flushes once more at the very end and would complain there
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return CLOSED_PIPE


def _plan(arguments: list[str] | None) -> int:
    parser = _parser()
    args = parser.parse_args(arguments)
    if len(args.states) > 2:
        parser.error("argument STATE: a plan is for one person or for two")
    if len(args.leave) > len(args.states):
        parser.error("argument --leave: one number for each person")
    for option, days in (("--free", args.free), ("--half", args.half)):
        if (2, 29) in days and not isleap(args.year):
            parser.error(f"argument {option}: {args.year} has no 29 February")
    for days in args.busy:
        if days[-1].year < args.year or days[0].year > args.year:
            parser.error(f"argument --busy: {days[0]} is not in {args.year}")
    busy = {day for days in args.busy for day in days}
    given = {date(args.year, *day) for day in args.free}
    half = {date(args.year, *day) for day in args.half}
    # one number is for both
    leave = args.leave if len(args.leave) == len(args.states) else (args.leave or [30]) * len(args.states)
    holidays = [public_holidays(args.year, state) for state in args.states]
    people = [Person(given.union(days), number, half) for days, number in zip(holidays, leave, strict=True)]

    if len(people) == 1:
        plans = [best_plan(args.year, people[0].holidays, people[0].leave, args.at_least, busy, half)]
    else:
        plans = [*best_shared_plan(args.year, *people, args.at_least, busy)]

    if args.ics:
        args.ics.write_text(to_ics(*plans, names=args.states), encoding="utf-8", newline="")

    if not plans[0]:
        there_is = [person.leave for person in people]
        print(f"{_leave(there_is)} {_verb('are', there_is)} not enough for a break of {_days(args.at_least)}.")
        return 1

    used = [sum(b.cost for b in plan) for plan in plans]
    off = sum(b.days for b in plans[0])
    where = " and ".join(STATES[state].english for state in args.states)
    together = " together" if len(people) == 2 else ""
    print(f"{where}, {args.year}: {_leave(used)} {_verb('become', used)} {_days(off)} off{together}\n")
    width = max(2, *(len(f"{b.cost:g}") for plan in plans for b in plan))
    for breaks in zip(*plans, strict=True):
        b = breaks[0]
        costs = [each.cost for each in breaks]
        cost = " and ".join(f"{cost:>{width}g}" for cost in costs)
        cost += " day of leave " if costs == [1] else " days of leave"
        names = ", ".join(_names(b, dict(zip(args.states, holidays, strict=True))))
        print(f"  {b.first:%a %d %b} to {b.last:%a %d %b}  {b.days:>2} days off for {cost}  {names}".rstrip())
    left = [person.leave - days for person, days in zip(people, used, strict=True)]
    if any(left):
        print(f"\n  {_leave(left)} {_verb('are', left)} left.")
    shared = set(people[0].holidays).intersection(*(person.holidays for person in people))
    print("\n" + draw_year(args.year, shared, *plans, color=sys.stdout.isatty()))
    return 0


def _names(b: Break, holidays: dict[str, dict[date, Name]]) -> list[str]:
    """The holidays in a break that are not on a weekend, and whose they are if only one of two people has them."""
    names = []
    for day in sorted({day for days in holidays.values() for day in days if b.first <= day <= b.last}):
        states = [state for state, days in holidays.items() if day in days]
        if day.weekday() < 5:
            name = holidays[states[0]][day].english
            names.append(name if len(states) == len(holidays) else f"{name} ({states[0]})")
    return names


def _days(count: float) -> str:
    return "1 day" if count == 1 else f"{count:g} days"


def _leave(days: list[float]) -> str:
    if len(days) == 2 and days[0] != days[1]:
        return f"{days[0]:g} and {days[1]:g} days of leave"
    return f"{_days(days[0])} of leave" + (" each" if len(days) == 2 else "")


def _verb(plural: str, days: list[float]) -> str:
    return {"are": "is", "become": "becomes"}[plural] if set(days) == {1} else plural


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bridgedays", description="Where to put your days of leave in Germany.")
    parser.add_argument(
        "states",
        nargs="+",
        type=str.upper,
        choices=STATES,
        metavar="STATE",
        help=f"one of {', '.join(STATES)}. Two of them plan for two people",
    )
    parser.add_argument("--year", type=_year, default=(date.today() + timedelta(60)).year)
    parser.add_argument(
        "--leave",
        type=_budget,
        action="append",
        default=[],
        metavar="DAYS",
        help="days of leave to spend (default 30), twice if two people do not have the same",
    )
    parser.add_argument(
        "--at-least", type=_count, default=9, metavar="DAYS", help="how long a break should be (default 9)"
    )
    parser.add_argument(
        "--free",
        type=_day,
        action="append",
        default=[],
        metavar="DD.MM.",
        help="a day your employer gives you for free, e.g. 24.12.",
    )
    parser.add_argument(
        "--half",
        type=_day,
        action="append",
        default=[],
        metavar="DD.MM.",
        help="a day that costs only half a day of leave, e.g. 24.12.",
    )
    parser.add_argument(
        "--busy",
        type=_range,
        action="append",
        default=[],
        metavar="FROM:TO",
        help="when you cannot leave, e.g. 2027-06-01:2027-07-15",
    )
    parser.add_argument("--ics", type=Path, metavar="FILE", help="also write the breaks to a calendar file")
    return parser


def _year(text: str) -> int:
    year = int(text)
    if year < FIRST_YEAR:
        raise argparse.ArgumentTypeError(f"only from {FIRST_YEAR} on")
    return year


def _count(text: str) -> int:
    count = int(text)
    if not 0 <= count <= 366:
        raise argparse.ArgumentTypeError("has to be between 0 and 366")
    return count


def _budget(text: str) -> float:
    days = float(text)
    if not 0 <= days <= 366:
        raise argparse.ArgumentTypeError("has to be between 0 and 366")
    if days % 0.5:
        raise argparse.ArgumentTypeError("has to be in whole or half days, e.g. 27.5")
    return days


def _day(text: str) -> tuple[int, int]:
    day, month = (int(part) for part in text.strip(".").split("."))
    date(2024, month, day)  # raises if there is no such day
    return month, day


def _range(text: str) -> list[date]:
    first, _, last = text.partition(":")
    start, end = date.fromisoformat(first), date.fromisoformat(last or first)
    if end < start:
        raise argparse.ArgumentTypeError(f"{end} is before {start}")
    return [start + timedelta(i) for i in range((end - start).days + 1)]


if __name__ == "__main__":
    sys.exit(main())
