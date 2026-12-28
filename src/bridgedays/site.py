"""Builds the website: plans everything there is to choose once, and puts the results next to a static page."""

import json
import shutil
import sys
from datetime import date, timedelta
from importlib.resources import files
from pathlib import Path

from .holidays import STATES, public_holidays
from .planner import best_plans

LENGTHS = (4, 9, 16)
MOST_LEAVE = 40
EVES = ("half", "free")
"""What 24 and 31 December can cost instead of a whole day of leave. Each has a file of its own."""


def build(target: Path, years: tuple[int, ...]) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for file in files("bridgedays").joinpath("web").iterdir():
        shutil.copy(str(file), target / file.name)
    for year in years:
        _write(target / f"{year}.json", {state: _state(year, state) for state in STATES})
        for eves in EVES:
            _write(target / f"{year}-{eves}.json", {state: plans_of(year, state, eves) for state in STATES})
    _write(target / "years.json", years)


def plans_of(year: int, state: str, eves: str = "whole") -> dict:
    """The plans for every length and every number of days of leave, each as a list of first and last days."""
    holidays = set(public_holidays(year, state))
    both = {date(year, 12, 24), date(year, 12, 31)}
    free, half = holidays | both if eves == "free" else holidays, both if eves == "half" else ()
    return {
        length: [
            [[_number(b.first, year), _number(b.last, year)] for b in plan]
            for plan in best_plans(year, free, MOST_LEAVE, length, half=half)
        ]
        for length in LENGTHS
    }


def _state(year: int, state: str) -> dict:
    return {
        "name": list(STATES[state]),
        "holidays": {_number(day, year): list(names) for day, names in public_holidays(year, state).items()},
        "plans": plans_of(year, state),
    }


def _number(day: date, year: int) -> int:
    """Days are counted from 1 January, which keeps the files small."""
    return (day - date(year, 1, 1)).days


def _write(file: Path, content: object) -> None:
    file.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    # in December everybody plans the next year
    year = (date.today() + timedelta(60)).year
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "site"), (year, year + 1))
