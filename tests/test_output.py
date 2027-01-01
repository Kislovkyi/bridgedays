import json
from datetime import UTC, date, datetime, timedelta

import pytest

from bridgedays.calendar import to_ics
from bridgedays.cli import main
from bridgedays.holidays import STATES, public_holidays
from bridgedays.planner import Break
from bridgedays.site import build

EASTER = Break(date(2027, 3, 26), date(2027, 3, 30), (date(2027, 3, 30),))


def test_calendar_file_ends_the_day_after():
    text = to_ics([EASTER], now=datetime(2027, 1, 1, tzinfo=UTC))

    assert "DTSTART;VALUE=DATE:20270326\r\nDTEND;VALUE=DATE:20270331\r\n" in text
    assert text.endswith("END:VCALENDAR\r\n")


def test_calendar_file_folds_long_lines():
    long = Break(date(2027, 1, 1), date(2027, 2, 14), tuple(date(2027, 1, day) for day in range(4, 30)))

    assert all(len(line) <= 75 for line in to_ics([long]).split("\r\n"))


def test_command_line(capsys, tmp_path):
    assert main(["sn", "--year", "2027", "--leave", "4", "--ics", str(tmp_path / "plan.ics")]) == 0

    out = capsys.readouterr().out
    assert "Saxony, 2027: 4 days of leave become 10 days off" in out
    assert "Good Friday, Easter Monday" in out
    assert (tmp_path / "plan.ics").exists()


def test_command_line_counts_days_the_employer_gives(capsys):
    main(["SN", "--year", "2027", "--leave", "5", "--free", "31.12.", "--busy", "2027-01-01:2027-12-24"])

    assert "Sat 25 Dec to Sun 02 Jan   9 days off for  4 days of leave" in capsys.readouterr().out


def test_command_line_says_when_leave_is_too_short(capsys):
    assert main(["SN", "--year", "2027", "--leave", "2"]) == 1
    assert "not enough" in capsys.readouterr().out


@pytest.mark.parametrize("arguments", [["XX"], ["SN", "--year", "1990"], ["SN", "--free", "31.02."]])
def test_command_line_refuses_nonsense(arguments):
    with pytest.raises(SystemExit):
        main(arguments)


def test_site_has_the_holidays_of_every_state(tmp_path):
    build(tmp_path, (2027, 2028))

    assert json.loads((tmp_path / "years.json").read_text()) == [2027, 2028]
    for year in (2027, 2028):
        states = json.loads((tmp_path / f"{year}.json").read_text())
        assert list(states) == list(STATES)
        for code, state in states.items():
            days = {date(year, 1, 1) + timedelta(int(day)): tuple(names) for day, names in state["holidays"].items()}
            assert days == public_holidays(year, code)
    assert {"index.html", "app.js", "planner.js"} <= {file.name for file in tmp_path.iterdir()}
