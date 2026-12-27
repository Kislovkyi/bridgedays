import pytest

from bridgedays.cli import main


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--leave", "-1"], "has to be between 0 and 366"),
        (["--free", "29.02."], "2027 has no 29 February"),
        (["--busy", "2027-07-15:2027-06-01"], "2027-06-01 is before 2027-07-15"),
        (["--busy", "2026-07-15"], "2026-07-15 is not in 2027"),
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
