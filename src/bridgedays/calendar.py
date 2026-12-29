"""An iCalendar file with the breaks of a plan, for any calendar app."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from .planner import Break


def to_ics(*plans: Sequence[Break], names: Sequence[str] = (), now: datetime | None = None) -> str:
    """One event for each break, with the days of leave. The names tell two people apart if theirs are not the same."""
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//bridgedays//EN"]
    for breaks in zip(*plans, strict=True):
        b = breaks[0]
        leave = [_leave(each) for each in breaks]
        if len(set(leave)) > 1:
            leave = [f"{name}: {days}" for name, days in zip(names, leave, strict=True)]
        else:
            leave = leave[:1]
        lines += [
            "BEGIN:VEVENT",
            f"UID:{b.first:%Y%m%d}-{b.last:%Y%m%d}@bridgedays",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{b.first:%Y%m%d}",
            f"DTEND;VALUE=DATE:{b.last + timedelta(1):%Y%m%d}",  # the end is exclusive
            f"SUMMARY:{b.days} days off",
            *_fold("DESCRIPTION:Days of leave: " + "\\n".join(leave).replace(",", "\\,")),
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    return "\r\n".join([*lines, "END:VCALENDAR", ""])


def _leave(b: Break) -> str:
    return ", ".join(f"{day:%d.%m.}" + (" (half)" if day in b.half else "") for day in b.leave) or "none"


def _fold(line: str, width: int = 74) -> list[str]:
    """Lines may not be longer than 75 bytes. The rest goes to the next line after a space."""
    return [line[:width], *(" " + line[i : i + width - 1] for i in range(width, len(line), width - 1))]
