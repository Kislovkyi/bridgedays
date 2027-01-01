import argparse
import os
import re
import sys
from calendar import isleap
from datetime import MAXYEAR, date, timedelta
from pathlib import Path

from .calendar import to_ics
from .holidays import FIRST_YEAR, STATES, Name, public_holidays
from .planner import Break, Person, best_plan_together, different_plans
from .terminal import draw_year

CLOSED_PIPE = 141
"""What a shell reports for other programs that stop because nobody reads their output any more."""

MOST_PLANS = 9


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
    for option, days in (("--free", args.free), ("--half", args.half)):
        if (2, 29) in days and not isleap(args.year):
            parser.error(f"argument {option}: {args.year} has no 29 February")
    for days in args.busy:
        if days[-1].year < args.year or days[0].year > args.year:
            parser.error(f"argument --busy: {days[0]} is not in {args.year}")
    if args.other and args.plans > 1:
        parser.error("argument --plans: works for one person only, not together with --with")
    given = {date(args.year, *day) for day in args.free}
    half = {date(args.year, *day) for day in args.half}
    busy = {day for days in args.busy for day in days}

    holidays = public_holidays(args.year, args.state)
    if args.other:
        return _plan_together(args, given, half, busy)
    free = set(holidays) | given
    plans = different_plans(args.year, free, args.leave, args.plans, args.at_least, busy, half)
    plan = plans[0] if plans else []

    if args.ics:
        args.ics.write_text(to_ics(plan), encoding="utf-8", newline="")

    if not plan:
        are = "is" if args.leave == 1 else "are"
        print(f"{_days(args.leave)} of leave {are} not enough for a break of {_days(args.at_least)}.")
        return 1

    _describe(f"{STATES[args.state].english}, {args.year}: ", plan, args.leave, holidays)
    print("\n" + draw_year(args.year, free, plan, color=sys.stdout.isatty()))
    for number, other in enumerate(plans[1:], 2):
        print()
        _describe(f"Plan {number}: ", other, args.leave, holidays)
    if len(plans) < args.plans:
        print("\nThere is no other plan with no more than half of the leave on the same days.")
    return 0


def _describe(title: str, plan: list[Break], leave: float, holidays: dict[date, Name]) -> None:
    used = sum(b.cost for b in plan)
    become = "becomes" if used == 1 else "become"
    print(f"{title}{_days(used)} of leave {become} {_days(sum(b.days for b in plan))} off\n")
    width = max(2, *(len(f"{b.cost:g}") for b in plan))
    for b in plan:
        names = [holidays[day].english for day in holidays if b.first <= day <= b.last and day.weekday() < 5]
        cost = f"{b.cost:>{width}g} " + ("day of leave " if b.cost == 1 else "days of leave")
        print(_line(b, cost, names))
    if left := leave - used:
        print(f"\n  {_days(left)} of leave {'is' if left == 1 else 'are'} left.")


def _plan_together(args: argparse.Namespace, given: set[date], half: set[date], busy: set[date]) -> int:
    """The same for two people who want to be off on the same days."""
    states = [args.state, args.other[0]]
    leave = [args.leave, args.leave if args.other[1] is None else args.other[1]]
    holidays = [public_holidays(args.year, state) for state in states]
    free = [set(days) | given for days in holidays]
    people = [Person(days, amount, half) for days, amount in zip(free, leave, strict=True)]
    plans = best_plan_together(args.year, *people, args.at_least, busy)

    if args.ics:
        args.ics.write_text(to_ics(plans[0], plans[1], names=states), encoding="utf-8", newline="")

    if not plans[0]:
        print(f"Not enough for a break of {_days(args.at_least)} together: {_both(leave)}.")
        return 1

    used = [sum(b.cost for b in plan) for plan in plans]
    off = sum(b.days for b in plans[0])
    where = " and ".join(dict.fromkeys(STATES[state].english for state in states))
    print(f"{where}, {args.year}: {_both(used)} become {_days(off)} off together\n")
    width = max(2, *(len(f"{b.cost:g}") for plan in plans for b in plan))
    for one, other in zip(*plans, strict=True):
        names = []
        for day in sorted(set(holidays[0]) | set(holidays[1])):
            if one.first <= day <= one.last and day.weekday() < 5:
                having = [state for state, days in zip(states, holidays, strict=True) if day in days]
                name = next(days[day].english for days in holidays if day in days)
                names.append(name if len(having) == 2 else f"{name} ({having[0]})")
        print(_line(one, f"{one.cost:>{width}g} and {other.cost:>{width}g} days of leave", names))
    for state, has, needs in zip(states, leave, used, strict=True):
        if left := has - needs:
            print(f"\n  {STATES[state].english}: {_days(left)} of leave {'is' if left == 1 else 'are'} left.")
    print("\n" + draw_year(args.year, free[0] & free[1], [*plans[0], *plans[1]], color=sys.stdout.isatty()))
    return 0


def _line(b: Break, cost: str, names: list[str]) -> str:
    return f"  {b.first:%a %d %b} to {b.last:%a %d %b}  {b.days:>2} days off for {cost}  {', '.join(names)}".rstrip()


def _both(leave: list[float]) -> str:
    one, other = leave
    return f"{_days(one)} of leave each" if one == other else f"{one:g} and {other:g} days of leave"


def _days(count: float) -> str:
    return "1 day" if count == 1 else f"{count:g} days"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bridgedays", description="Where to put your days of leave in Germany.")
    parser.add_argument("state", type=str.upper, choices=STATES, metavar="STATE", help=f"one of {', '.join(STATES)}")
    parser.add_argument(
        "--with",
        type=_other,
        dest="other",
        metavar="STATE[:DAYS]",
        help="plan for two who want to be off together: where the other one works, and that person's days of leave "
        "if they are not the same",
    )
    parser.add_argument("--year", type=_year, default=(date.today() + timedelta(60)).year)
    parser.add_argument("--leave", type=_leave, default=30, metavar="DAYS", help="days of leave to spend (default 30)")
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
    parser.add_argument(
        "--plans",
        type=_plans,
        default=1,
        metavar="COUNT",
        help="how many plans to show. The others have no more than half of the leave on the same days",
    )
    parser.add_argument(
        "--ics", type=Path, metavar="FILE", help="also write the breaks of the best plan to a calendar file"
    )
    return parser


# argparse shows what these say. For any other error it would show the name of the function.


def _year(text: str) -> int:
    year = _whole(text)
    # a plan looks at the first days of the year after it, and Python has no dates after 9999
    if not FIRST_YEAR <= year < MAXYEAR:
        raise argparse.ArgumentTypeError(f"has to be between {FIRST_YEAR} and {MAXYEAR - 1}")
    return year


def _count(text: str) -> int:
    count = _whole(text)
    if not 0 <= count <= 366:
        raise argparse.ArgumentTypeError("has to be between 0 and 366")
    return count


def _plans(text: str) -> int:
    count = _whole(text)
    if not 1 <= count <= MOST_PLANS:
        raise argparse.ArgumentTypeError(f"has to be between 1 and {MOST_PLANS}")
    return count


def _whole(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text} is not a whole number") from None


def _leave(text: str) -> float:
    try:
        days = float(text.replace(",", "."))
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text} is not a number of days, e.g. 28 or 27.5") from None
    if not 0 <= days <= 366:
        raise argparse.ArgumentTypeError("has to be between 0 and 366")
    if days % 0.5:
        raise argparse.ArgumentTypeError("has to be in whole or half days, e.g. 27.5")
    return days


def _other(text: str) -> tuple[str, float | None]:
    state, colon, days = text.partition(":")
    if state.upper() not in STATES:
        raise argparse.ArgumentTypeError(f"{state} is not one of {', '.join(STATES)}")
    return state.upper(), _leave(days) if colon else None


def _day(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d\d?)\.(\d\d?)\.?", text)
    if not match:
        raise argparse.ArgumentTypeError(f"{text} is not a day of the year, write it like 24.12.")
    day, month = int(match[1]), int(match[2])
    try:
        date(2024, month, day)
    except ValueError:
        raise argparse.ArgumentTypeError(f"there is no {text}") from None
    return month, day


def _range(text: str) -> list[date]:
    first, _, last = text.partition(":")
    start, end = _date(first), _date(last or first)
    if end < start:
        raise argparse.ArgumentTypeError(f"{end} is before {start}")
    return [start + timedelta(i) for i in range((end - start).days + 1)]


def _date(text: str) -> date:
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", text):
        raise argparse.ArgumentTypeError(f"{text or 'nothing'} is not a date, write it like 2027-06-01")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"there is no {text}") from None


if __name__ == "__main__":
    sys.exit(main())
