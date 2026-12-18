"""When is the next stand-up reminder due? Pure functions, easy to test."""

from datetime import datetime, timedelta

WEEKDAYS = (0, 1, 2, 3, 4)   # Monday to Friday


def parse_hhmm(text):
    """'09:00' -> (9, 0). Raises ValueError for anything else."""
    hours, sep, minutes = (text or "").strip().partition(":")
    if not sep or not hours.isdigit() or not minutes.isdigit():
        raise ValueError(f"time must look like 09:00, not {text!r}")
    h, m = int(hours), int(minutes)
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(f"time out of range: {text!r}")
    return h, m


def next_standup(now, hhmm="09:00", days=WEEKDAYS):
    """The first stand-up time strictly after `now`, on one of `days`."""
    h, m = parse_hhmm(hhmm)
    candidate = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    for _ in range(8):
        if candidate.weekday() in days:
            return candidate
        candidate += timedelta(days=1)
    raise ValueError("no stand-up days selected")


def seconds_until(now, moment):
    return max(0.0, (moment - now).total_seconds())


def describe(moment, now=None):
    """'today at 09:00', 'tomorrow at 09:00' or 'Monday at 09:00'."""
    now = now or datetime.now(moment.tzinfo)
    if moment.date() == now.date():
        day = "today"
    elif moment.date() == (now + timedelta(days=1)).date():
        day = "tomorrow"
    else:
        day = moment.strftime("%A")
    return f"{day} at {moment:%H:%M}"
