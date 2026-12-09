from datetime import date


def parse_date(s):
    """Parse a DD/MM/YYYY string into a date."""
    d, m, y = s.split("/")
    return date(int(y), int(m), int(d))
