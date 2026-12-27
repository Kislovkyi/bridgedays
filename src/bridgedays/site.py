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


def build(target: Path, years: tuple[int, ...]) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for file in files("bridgedays").joinpath("web").iterdir():
        shutil.copy(str(file), target / file.name)
    for year in years:
        (target / f"{year}.json").write_text(
            json.dumps(plans_of(year), ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
    (target / "years.json").write_text(json.dumps(years), encoding="utf-8")


def plans_of(year: int) -> dict:
    """Days are counted from 1 January, which keeps the file small."""
    first = date(year, 1, 1)

    def number(day: date) -> int:
        return (day - first).days

    result = {}
    for state, name in STATES.items():
        holidays = public_holidays(year, state)
        result[state] = {
            "name": list(name),
            "holidays": {number(day): list(names) for day, names in holidays.items()},
            "plans": {
                length: [
                    [[number(b.first), number(b.last)] for b in plan]
                    for plan in best_plans(year, holidays, MOST_LEAVE, length)
                ]
                for length in LENGTHS
            },
        }
    return result


if __name__ == "__main__":
    # in December everybody plans the next year
    year = (date.today() + timedelta(60)).year
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "site"), (year, year + 1))
