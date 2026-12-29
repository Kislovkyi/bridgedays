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
        (["--busy", "2027-07-15:2027-06-01"], "2027-06-01 is before 2027-07-15"),
        (["--busy", "2026-07-15"], "2026-07-15 is not in 2027"),
        (["--leave", "20", "--leave", "30"], "argument --leave: one number for each person"),
    ],
)
def test_says_what_is_wrong(options, message, capsys):
    with pytest.raises(SystemExit):
        main(["SN", "--year", "2027", *options])
    assert message in capsys.readouterr().err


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


def test_two_people(capsys, tmp_path):
    # Epiphany is a Wednesday, and only Bavaria has it. Women's Day is a Monday, and only Berlin has it
    busy = ["--busy", "2027-04-01:2027-12-31"]
    file = tmp_path / "plan.ics"
    assert main(["BY", "BE", "--year", "2027", "--leave", "9", "--leave", "10", *busy, "--ics", str(file)]) == 0

    out = capsys.readouterr().out
    assert "Bavaria and Berlin, 2027: 9 days of leave each become 19 days off together" in out
    assert "10 days off for  4 and  5 days of leave  New Year's Day, Epiphany (BY)" in out
    assert " 9 days off for  5 and  4 days of leave  International Women's Day (BE)" in out
    assert "0 and 1 days of leave are left." in out
    assert " [5 (6 [7 [8  9 10" in out
    assert "[1 leave for both   (1 leave for one, a holiday for the other" in out
    leave = file.read_text().replace("\n ", "").replace("\\,", ",")
    assert "Days of leave: BY: 04.01., 05.01., 07.01., 08.01.\\nBE: 04.01., 05.01., 06.01., 07.01., 08.01.\n" in leave


def test_two_people_with_the_same_days(capsys, tmp_path):
    file = tmp_path / "plan.ics"
    assert main(["HH", "HB", "--year", "2027", "--leave", "4", "--ics", str(file)]) == 0

    out = capsys.readouterr().out
    assert "Hamburg and Bremen, 2027: 4 days of leave each become 10 days off together" in out
    assert "for both" not in out
    assert "Days of leave: 2" in file.read_text() or "Days of leave: 3" in file.read_text()  # before or after Easter


def test_two_people_who_cannot_go(capsys):
    assert main(["BY", "BE", "--year", "2027", "--leave", "1", "--leave", "30"]) == 1
    assert "1 and 30 days of leave are not enough for a break of 9 days." in capsys.readouterr().out


def test_three_people_are_too_many(capsys):
    with pytest.raises(SystemExit):
        main(["BY", "BE", "SN"])
    assert "a plan is for one person or for two" in capsys.readouterr().err


def test_keeps_the_columns_straight_when_a_break_costs_half_a_day(capsys):
    main(["SN", "--year", "2027", "--leave", "6.5", "--at-least", "3", "--half", "24.12."])

    lines = [line for line in capsys.readouterr().out.splitlines() if " days off for " in line]
    assert any(" for 0.5 days of leave" in line for line in lines)
    assert len({line.index(" day", line.index(" for ")) for line in lines}) == 1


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
