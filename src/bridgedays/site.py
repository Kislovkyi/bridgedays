"""Builds the website: a static page, and the holidays of every state for the years there are to choose."""

import json
import shutil
import sys
from datetime import date, timedelta
from importlib.resources import files
from pathlib import Path

from .holidays import STATES, public_holidays


def build(target: Path, years: tuple[int, ...]) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for file in files("bridgedays").joinpath("web").iterdir():
        shutil.copy(str(file), target / file.name)
    for year in years:
        _write(target / f"{year}.json", {state: _state(year, state) for state in STATES})
    _write(target / "years.json", years)


def _state(year: int, state: str) -> dict:
    first = date(year, 1, 1)
    return {
        "name": list(STATES[state]),
        # days are counted from 1 January, like in planner.js
        "holidays": {(day - first).days: list(names) for day, names in public_holidays(year, state).items()},
    }


def _write(file: Path, content: object) -> None:
    file.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    # in December everybody plans the next year
    year = (date.today() + timedelta(60)).year
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "site"), (year, year + 1))
