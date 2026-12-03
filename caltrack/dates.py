"""Date helpers. No function here reads the system clock."""
import calendar
import re
from datetime import date

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def parse_date(text):
    """Parse strict YYYY-MM-DD. Raise ValueError on any other input."""
    if not _DATE_RE.fullmatch(text or ""):
        raise ValueError(f"bad date '{text}'")
    d = date.fromisoformat(text)
    if not 1900 <= d.year <= 2100:
        raise ValueError(f"date out of range '{text}'")
    return d


def add_months(d, n):
    """Move d by n months. Clamp to the last day of a shorter month."""
    total = d.year * 12 + (d.month - 1) + n
    year, month = divmod(total, 12)
    month += 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)
