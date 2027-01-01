import os
import subprocess
import sys
from pathlib import Path

import pytest

import bridgedays
from bridgedays.cli import main


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--leave", "-1"], "has to be between 0 and 366"),
        (["--leave", "27.3"], "has to be in whole or half days"),
        (["--leave", "nan"], "has to be between 0 and 366"),
        (["--free", "29.02."], "argument --free: 2027 has no 29 February"),
        (["--half", "29.02."], "argument --half: 2027 has no 29 February"),
        (["--with", "XX"], "argument --with: XX is not one of BW, BY"),
        (["--with", "BE:27.3"], "argument --with: has to be in whole or half days"),
        (["--busy", "2027-07-15:2027-06-01"], "2027-06-01 is before 2027-07-15"),
        (["--busy", "2026-07-15"], "2026-07-15 is not in 2027"),
        (["--leave", "all"], "argument --leave: all is not a number of days, e.g. 28 or 27.5"),
        (["--with", "BE:all"], "argument --with: all is not a number of days"),
        (["--at-least", "9.5"], "argument --at-least: 9.5 is not a whole number"),
        (["--year", "next"], "argument --year: next is not a whole number"),
        (["--year", "9999"], "argument --year: has to be between 2023 and 9998"),
        (["--free", "24/12"], "argument --free: 24/12 is not a day of the year, write it like 24.12."),
        (["--half", "31.02."], "argument --half: there is no 31.02."),
        (["--busy", "1.6.:15.6."], "argument --busy: 1.6. is not a date, write it like 2027-06-01"),
        (["--busy", ":2027-06-01"], "argument --busy: nothing is not a date"),
        (["--plans", "0"], "argument --plans: has to be between 1 and 9"),
        (["--plans", "2", "--with", "BE"], "argument --plans: works for one person only"),
        (["--busy", "2027-02-29"], "argument --busy: there is no 2027-02-29"),
    ],
)
def test_says_what_is_wrong(options, message, capsys):
    with pytest.raises(SystemExit):
        main(["SN", "--year", "2027", *options])
    assert message in capsys.readouterr().err


def test_half_days_of_leave_can_be_written_with_a_comma(capsys):
    outputs = [
        (main(["SN", "--year", "2027", "--leave", leave]), capsys.readouterr().out) for leave in ("27,5", "27.5")
    ]

    assert outputs[0] == outputs[1]
    assert outputs[0][0] == 0


def test_the_last_year_there_is():
    assert main(["SN", "--year", "9998"]) == 0


def test_speaks_of_one_day(capsys):
    main(["SN", "--year", "2027", "--leave", "1", "--at-least", "4"])
    assert "1 day of leave becomes 5 days off" in capsys.readouterr().out


def test_a_holiday_that_exists_once(capsys):
    # 8 May 2025 is a Thursday
    busy = ["--busy", "2025-01-01:2025-05-04", "--busy", "2025-05-20:2025-12-31"]
    assert main(["BE", "--year", "2025", "--leave", "1", "--at-least", "4", *busy]) == 0
    assert "Liberation Day" in capsys.readouterr().out


def test_half_days(capsys, tmp_path):
    half = ["--half", "24.12.", "--half", "31.12.", "--busy", "2027-01-01:2027-12-17"]
    assert main(["SN", "--year", "2027", "--leave", "5.5", *half, "--ics", str(tmp_path / "plan.ics")]) == 0

    out = capsys.readouterr().out
    assert "Saxony, 2027: 5 days of leave become 10 days off" in out
    assert "Fri 24 Dec to Sun 02 Jan  10 days off for  5 days of leave" in out
    assert "0.5 days of leave are left." in out
    assert "24.12. (half)\\, 27.12." in (tmp_path / "plan.ics").read_text().replace("\n ", "")


def test_keeps_the_columns_straight_when_a_break_costs_half_a_day(capsys):
    main(["SN", "--year", "2027", "--leave", "6.5", "--at-least", "3", "--half", "24.12."])

    lines = [line for line in capsys.readouterr().out.splitlines() if " days off for " in line]
    assert any(" for 0.5 days of leave" in line for line in lines)
    assert len({line.index(" day", line.index(" for ")) for line in lines}) == 1


def test_several_plans(capsys, tmp_path):
    assert main(["SN", "--year", "2027", "--leave", "5", "--plans", "3", "--ics", str(tmp_path / "plan.ics")]) == 0

    out = capsys.readouterr().out
    assert [line for line in out.splitlines() if "become" in line] == [
        "Saxony, 2027: 5 days of leave become 11 days off",
        "Plan 2: 5 days of leave become 11 days off",
        "Plan 3: 5 days of leave become 10 days off",
    ]
    assert (tmp_path / "plan.ics").read_text().count("BEGIN:VEVENT") == 1


def test_says_when_there_is_no_other_plan(capsys):
    only_easter = ["--busy", "2027-01-01:2027-03-19", "--busy", "2027-03-30:2027-12-31"]
    assert main(["SN", "--year", "2027", "--leave", "4", "--plans", "2", *only_easter]) == 0
    assert "There is no other plan with no more than half of the leave on the same days." in capsys.readouterr().out


def test_two_people(capsys, tmp_path):
    # Epiphany is a holiday in Bavaria and not in Berlin
    only_january = ["--busy", "2027-01-11:2027-12-31", "--ics", str(tmp_path / "plan.ics")]
    assert main(["BY", "--with", "be:5", "--year", "2027", "--leave", "6", *only_january]) == 0

    out = capsys.readouterr().out
    assert "Bavaria and Berlin, 2027: 4 and 5 days of leave become 10 days off together" in out
    assert "10 days off for  4 and  5 days of leave  New Year's Day, Epiphany (BY)\n" in out
    assert "Bavaria: 2 days of leave are left." in out
    assert "Berlin: " not in out
    note = (tmp_path / "plan.ics").read_text().replace("\n ", "")
    assert "in BY: 04.01.\\, 05.01.\\, 07.01.\\, 08.01.\\nDays of leave in BE: 04.01.\\, 05.01.\\, 06.01.\\, " in note


def test_two_people_need_enough_leave_both(capsys):
    assert main(["BY", "--with", "BE:1", "--year", "2027"]) == 1
    assert "Not enough for a break of 9 days together: 30 and 1 days of leave." in capsys.readouterr().out


def test_stops_quietly_when_nobody_reads_on():
    """Like `bridgedays SN | head -1`, only that head is gone before the first line, which is always the same."""
    reading, writing = os.pipe()
    os.close(reading)
    environment = os.environ | {"PYTHONPATH": str(Path(bridgedays.__file__).parents[1])}
    try:
        command = [sys.executable, "-m", "bridgedays", "SN"]
        result = subprocess.run(command, stdout=writing, stderr=subprocess.PIPE, env=environment)
    finally:
        os.close(writing)

    assert (result.returncode, result.stderr) == (141, b"")
