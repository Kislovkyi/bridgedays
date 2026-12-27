"""Public holidays in Germany. Nearly every state has a list of its own."""

from datetime import date, timedelta
from typing import NamedTuple


class Name(NamedTuple):
    german: str
    english: str


STATES = {
    "BW": Name("Baden-Württemberg", "Baden-Württemberg"),
    "BY": Name("Bayern", "Bavaria"),
    "BE": Name("Berlin", "Berlin"),
    "BB": Name("Brandenburg", "Brandenburg"),
    "HB": Name("Bremen", "Bremen"),
    "HH": Name("Hamburg", "Hamburg"),
    "HE": Name("Hessen", "Hesse"),
    "MV": Name("Mecklenburg-Vorpommern", "Mecklenburg-Western Pomerania"),
    "NI": Name("Niedersachsen", "Lower Saxony"),
    "NW": Name("Nordrhein-Westfalen", "North Rhine-Westphalia"),
    "RP": Name("Rheinland-Pfalz", "Rhineland-Palatinate"),
    "SL": Name("Saarland", "Saarland"),
    "SN": Name("Sachsen", "Saxony"),
    "ST": Name("Sachsen-Anhalt", "Saxony-Anhalt"),
    "SH": Name("Schleswig-Holstein", "Schleswig-Holstein"),
    "TH": Name("Thüringen", "Thuringia"),
}

# Mecklenburg-Vorpommern was the last state to add a holiday, in 2023.
FIRST_YEAR = 2023


def public_holidays(year: int, state: str) -> dict[date, Name]:
    """All days off by law in the whole state.

    Leaves out what only applies in some towns: the Augsburg peace festival, Assumption Day in
    the Catholic parts of Bavaria, and Corpus Christi in parts of Saxony and Thuringia.
    """
    if state not in STATES:
        raise ValueError(f"{state} is not a German state. Use one of {', '.join(STATES)}.")
    if year < FIRST_YEAR:
        raise ValueError(f"The rules in here are only right from {FIRST_YEAR} on.")

    easter = easter_sunday(year)
    days = {
        date(year, 1, 1): Name("Neujahr", "New Year's Day"),
        easter - timedelta(2): Name("Karfreitag", "Good Friday"),
        easter + timedelta(1): Name("Ostermontag", "Easter Monday"),
        date(year, 5, 1): Name("Tag der Arbeit", "Labour Day"),
        easter + timedelta(39): Name("Christi Himmelfahrt", "Ascension Day"),
        easter + timedelta(50): Name("Pfingstmontag", "Whit Monday"),
        date(year, 10, 3): Name("Tag der Deutschen Einheit", "German Unity Day"),
        date(year, 12, 25): Name("1. Weihnachtstag", "Christmas Day"),
        date(year, 12, 26): Name("2. Weihnachtstag", "Boxing Day"),
    }

    def add(day: date, german: str, english: str, *states: str) -> None:
        if state in states:
            days[day] = Name(german, english)

    add(date(year, 1, 6), "Heilige Drei Könige", "Epiphany", "BW", "BY", "ST")
    add(date(year, 3, 8), "Internationaler Frauentag", "International Women's Day", "BE", "MV")
    add(easter, "Ostersonntag", "Easter Sunday", "BB")
    add(easter + timedelta(49), "Pfingstsonntag", "Whit Sunday", "BB")
    add(easter + timedelta(60), "Fronleichnam", "Corpus Christi", "BW", "BY", "HE", "NW", "RP", "SL")
    add(date(year, 8, 15), "Mariä Himmelfahrt", "Assumption Day", "SL")
    add(date(year, 9, 20), "Weltkindertag", "World Children's Day", "TH")
    add(date(year, 10, 31), "Reformationstag", "Reformation Day",
        "BB", "HB", "HH", "MV", "NI", "SN", "ST", "SH", "TH")  # fmt: skip
    add(date(year, 11, 1), "Allerheiligen", "All Saints' Day", "BW", "BY", "NW", "RP", "SL")
    add(repentance_day(year), "Buß- und Bettag", "Repentance Day", "SN")
    # only once each, 80 years after the end of the war and 75 years after the uprising in East Germany
    if year == 2025:
        add(date(2025, 5, 8), "Tag der Befreiung", "Liberation Day", "BE")
    if year == 2028:
        add(date(2028, 6, 17), "75. Jahrestag des Volksaufstands", "Anniversary of the 1953 uprising", "BE")
    return dict(sorted(days.items()))


def easter_sunday(year: int) -> date:
    """The first Sunday after the first full moon of spring, by the rule of Gauss as corrected by Lichtenberg."""
    century = year // 100
    moon = 15 + (3 * century + 3) // 4 - (8 * century + 13) // 25
    sun = 2 - (3 * century + 3) // 4
    a = year % 19
    d = (19 * a + moon) % 30
    limit = 21 + d - (d + a // 11) // 29
    sunday = 7 - (year + year // 4 + sun) % 7
    return date(year, 3, 1) + timedelta(limit + 7 - (limit - sunday) % 7 - 1)


def repentance_day(year: int) -> date:
    """The Wednesday before 23 November."""
    day = date(year, 11, 22)
    return day - timedelta((day.weekday() - 2) % 7)
