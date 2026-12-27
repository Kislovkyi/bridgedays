"""The year as a picture for the terminal: one row per month, with the weekends below each other."""

from collections.abc import Collection, Iterable
from datetime import date, timedelta

from .planner import Break

LEAVE, OFF, HOLIDAY, DIM, RESET = (
    "\x1b[48;5;209;38;5;16m",
    "\x1b[48;5;223;38;5;16m",
    "\x1b[1m",
    "\x1b[38;5;244m",
    "\x1b[0m",
)


def draw_year(year: int, holidays: Collection[date], plan: Iterable[Break], *, color: bool = True) -> str:
    leave = {day for b in plan for day in b.leave}
    rows = ["     " + "".join(f"{name:>3}" for name in ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su") * 6)[: 37 * 3]]
    for month in range(1, 13):
        day = date(year, month, 1)
        cells = "   " * day.weekday()
        while day.month == month:
            text = f"{day.day:>3}"
            if day in leave:
                cells += f"{LEAVE}{text}{RESET}" if color else f"{'[' + str(day.day):>3}"
            elif day.weekday() >= 5 or day in holidays:
                cells += f"{OFF}{HOLIDAY if day in holidays else ''}{text}{RESET}" if color else text
            else:
                cells += f"{DIM}{text}{RESET}" if color else "  ."
            day += timedelta(1)
        rows.append(f"{date(year, month, 1):%b}  {cells}")
    return "\n".join(rows)
