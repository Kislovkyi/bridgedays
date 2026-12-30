"""An iCalendar file with the breaks of a plan, for any calendar app."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from .planner import Break


def to_ics(*plans: Sequence[Break], names: Sequence[str] = ("",), now: datetime | None = None) -> str:
    """One plan, or those of two people with the same breaks and different days of leave."""
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//bridgedays//EN"]
    for breaks in zip(*plans, strict=True):
        b = breaks[0]
        leave = "\\n".join(_leave(each, name) for each, name in zip(breaks, names, strict=True))
        lines += [
            "BEGIN:VEVENT",
            f"UID:{b.first:%Y%m%d}-{b.last:%Y%m%d}@bridgedays",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{b.first:%Y%m%d}",
            f"DTEND;VALUE=DATE:{b.last + timedelta(1):%Y%m%d}",  # the end is exclusive
            f"SUMMARY:{b.days} days off",
            *_fold(f"DESCRIPTION:{leave}".replace(",", "\\,")),
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    return "\r\n".join([*lines, "END:VCALENDAR", ""])


def _leave(b: Break, name: str) -> str:
    days = ", ".join(f"{day:%d.%m.}" + (" (half)" if day in b.half else "") for day in b.leave)
    return f"Days of leave{' in ' + name if name else ''}: {days or 'none'}"


def _fold(line: str, width: int = 74) -> list[str]:
    """Lines may not be longer than 75 bytes. The rest goes to the next line after a space."""
    return [line[:width], *(" " + line[i : i + width - 1] for i in range(width, len(line), width - 1))]
