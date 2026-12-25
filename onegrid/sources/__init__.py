"""Activity sources.

A source is a module in this package with one function:

    fetch(username: str, start: date, end: date) -> dict[date, int]

It returns the count for each active day from start to end, using the source's
own calendar dates. It must raise on any problem: an empty result means "no
activity", never "the request failed".
"""
from importlib import import_module


def fetch(name, username, start, end):
    days = import_module(f"{__name__}.{name}").fetch(username, start, end)
    return {d: n for d, n in days.items() if n > 0 and start <= d <= end}
