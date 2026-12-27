from datetime import date

import holidays as independent
import pytest

from bridgedays.holidays import STATES, easter_sunday, public_holidays


@pytest.mark.parametrize("state", STATES)
def test_agrees_with_the_holidays_package(state):
    for year in range(2023, 2041):
        ours = set(public_holidays(year, state))
        theirs = set(independent.Germany(subdiv=state, years=year))
        # a one-off in Berlin, 80 and 75 years after 1945 and 1953
        theirs -= {date(2025, 5, 8), date(2028, 6, 17)}
        assert ours == theirs, year


@pytest.mark.parametrize("day", ["2024-03-31", "2025-04-20", "2026-04-05", "2027-03-28", "2038-04-25"])
def test_easter(day):
    day = date.fromisoformat(day)
    assert easter_sunday(day.year) == day


def test_refuses_what_it_does_not_know():
    with pytest.raises(ValueError, match="not a German state"):
        public_holidays(2027, "XX")
    with pytest.raises(ValueError, match="2023"):
        public_holidays(1999, "SN")
