import argparse
import os
import sys
from calendar import isleap
from datetime import date, timedelta
from pathlib import Path

from .calendar import to_ics
from .holidays import FIRST_YEAR, STATES, public_holidays
from .planner import best_plan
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
    holidays = public_holidays(args.year, args.state)
    for option, days in (("--free", args.free), ("--half", args.half)):
        if (2, 29) in days and not isleap(args.year):
            parser.error(f"argument {option}: {args.year} has no 29 February")
    free = set(holidays) | {date(args.year, *day) for day in args.free}
    half = {date(args.year, *day) for day in args.half}
    for days in args.busy:
        if days[-1].year < args.year or days[0].year > args.year:
            parser.error(f"argument --busy: {days[0]} is not in {args.year}")
    busy = {day for days in args.busy for day in days}
    plan = best_plan(args.year, free, args.leave, args.at_least, busy, half)

    if args.ics:
        args.ics.write_text(to_ics(plan), encoding="utf-8", newline="")

    if not plan:
        are = "is" if args.leave == 1 else "are"
        print(f"{_days(args.leave)} of leave {are} not enough for a break of {_days(args.at_least)}.")
        return 1

    used = sum(b.cost for b in plan)
    become = "becomes" if used == 1 else "become"
    off = sum(b.days for b in plan)
    print(f"{STATES[args.state].english}, {args.year}: {_days(used)} of leave {become} {_days(off)} off\n")
    width = max(2, *(len(f"{b.cost:g}") for b in plan))
    for b in plan:
        names = [holidays[day].english for day in holidays if b.first <= day <= b.last and day.weekday() < 5]
        cost = f"{b.cost:>{width}g} " + ("day of leave " if b.cost == 1 else "days of leave")
        line = f"  {b.first:%a %d %b} to {b.last:%a %d %b}  {b.days:>2} days off for {cost}  {', '.join(names)}"
        print(line.rstrip())
    if left := args.leave - used:
        print(f"\n  {_days(left)} of leave {'is' if left == 1 else 'are'} left.")
    print("\n" + draw_year(args.year, free, plan, color=sys.stdout.isatty()))
    return 0


def _days(count: float) -> str:
    return "1 day" if count == 1 else f"{count:g} days"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bridgedays", description="Where to put your days of leave in Germany.")
    parser.add_argument("state", type=str.upper, choices=STATES, metavar="STATE", help=f"one of {', '.join(STATES)}")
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


def _leave(text: str) -> float:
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
