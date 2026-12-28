import json
from datetime import UTC, date, datetime

import pytest

from bridgedays.calendar import to_ics
from bridgedays.cli import main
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


def test_site_has_a_plan_for_every_choice(tmp_path):
    build(tmp_path, (2027,))

    whole = {code: state["plans"] for code, state in json.loads((tmp_path / "2027.json").read_text()).items()}
    half, free = (json.loads((tmp_path / f"2027-{eves}.json").read_text()) for eves in ("half", "free"))
    for data in (whole, half, free):
        assert len(data) == 16
        assert all(len(plans) == 41 for state in data.values() for plans in state.values())
    assert json.loads((tmp_path / "years.json").read_text()) == [2027]

    # 24 and 31 December 2027 are Fridays. If they cost less, there is never less time off, and often more
    def off(data, state, length, leave):
        return sum(last - first + 1 for first, last in data[state][length][leave])

    choices = [(state, length, leave) for state in whole for length in whole[state] for leave in range(41)]
    assert all(off(whole, *c) <= off(half, *c) <= off(free, *c) for c in choices)
    assert off(whole, "SN", "9", 30) < off(half, "SN", "9", 30) < off(free, "SN", "9", 30)
