import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

from .calendar import to_ics
from .holidays import FIRST_YEAR, STATES, public_holidays
from .planner import best_plan
from .terminal import draw_year


def main(arguments: list[str] | None = None) -> int:
    args = _parser().parse_args(arguments)
    holidays = public_holidays(args.year, args.state)
    free = set(holidays) | {date(args.year, *day) for day in args.free}
    busy = {day for days in args.busy for day in days}
    plan = best_plan(args.year, free, args.leave, args.at_least, busy)

    if args.ics:
        args.ics.write_text(to_ics(plan), encoding="utf-8", newline="")

    if not plan:
        print(f"{args.leave} days of leave are not enough for a break of {args.at_least} days.")
        return 1

    used = sum(len(b.leave) for b in plan)
    print(
        f"{STATES[args.state].english}, {args.year}: {used} days of leave become {sum(b.days for b in plan)} days off\n"
    )
    for b in plan:
        names = [holidays[day].english for day in holidays if b.first <= day <= b.last and day.weekday() < 5]
        why = f"  {', '.join(names)}" if names else ""
        print(
            f"  {b.first:%a %d %b} to {b.last:%a %d %b}  {b.days:>2} days off for {len(b.leave):>2} days of leave{why}"
        )
    if used < args.leave:
        print(f"\n  {args.leave - used} days of leave are left.")
    print("\n" + draw_year(args.year, free, plan, color=sys.stdout.isatty()))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bridgedays", description="Where to put your days of leave in Germany.")
    parser.add_argument("state", type=str.upper, choices=STATES, metavar="STATE", help=f"one of {', '.join(STATES)}")
    parser.add_argument("--year", type=_year, default=(date.today() + timedelta(60)).year)
    parser.add_argument("--leave", type=int, default=30, metavar="DAYS", help="days of leave to spend (default 30)")
    parser.add_argument(
        "--at-least", type=int, default=9, metavar="DAYS", help="how long a break should be (default 9)"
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


def _day(text: str) -> tuple[int, int]:
    day, month = (int(part) for part in text.strip(".").split("."))
    date(2024, month, day)  # raises if there is no such day
    return month, day


def _range(text: str) -> list[date]:
    first, _, last = text.partition(":")
    start, end = date.fromisoformat(first), date.fromisoformat(last or first)
    return [start + timedelta(i) for i in range((end - start).days + 1)]


if __name__ == "__main__":
    sys.exit(main())
