from datetime import date, timedelta

import pytest

from onegrid import activity
from onegrid.store import Snapshot

T = [1, 2, 4, 7]


def series(end, values):
    """Levels for consecutive days, the last one being `end`."""
    first = end - timedelta(days=len(values) - 1)
    return {first + timedelta(days=i): v for i, v in enumerate(values)}


@pytest.mark.parametrize("today, start", [
    (date(2026, 12, 25), date(2025, 12, 21)),   # Friday
    (date(2026, 12, 26), date(2025, 12, 21)),   # Saturday, a full last column
    (date(2026, 12, 27), date(2025, 12, 28)),   # Sunday starts a new column
    (date(2027, 1, 1), date(2025, 12, 28)),     # touches three calendar years
])
def test_window_starts_on_a_sunday_and_has_53_columns(today, start):
    assert activity.window(today) == (start, today)
    assert start.weekday() == 6
    assert (today - start).days // 7 == 52


def test_leap_day_is_included():
    start, end = activity.window(date(2028, 3, 1))
    days = activity.dates(start, end)
    assert date(2028, 2, 29) in days
    assert len(days) == len(set(days)) == (end - start).days + 1


@pytest.mark.parametrize("count, expected", [(0, 0), (1, 1), (2, 2), (3, 2), (4, 3), (6, 3), (7, 4), (500, 4)])
def test_level(count, expected):
    assert activity.level(count, T) == expected


def test_combine_takes_the_higher_level_and_never_adds():
    d = date(2026, 1, 1)
    assert activity.combine([{d: 2}, {d: 3}]) == {d: 3}
    assert activity.combine([{d: 1}, {d: 1}]) == {d: 1}


def test_combine_with_an_unknown_source():
    d = date(2026, 1, 1)
    assert activity.combine([{d: None}, {d: 2}]) == {d: 2}
    assert activity.combine([{d: None}, {d: 0}]) == {d: None}


def test_stale_source_has_unknown_days_from_the_fetch_day_on():
    end = date(2026, 1, 5)
    snap = Snapshot(date(2026, 1, 3), {date(2026, 1, 1): 1})
    levels = activity.source_levels(snap, T, date(2026, 1, 1), end)
    assert list(levels.values()) == [1, 0, None, None, None]


def test_fresh_source_has_no_unknown_days():
    end = date(2026, 1, 2)
    levels = activity.source_levels(Snapshot(end, {}), T, date(2026, 1, 1), end)
    assert list(levels.values()) == [0, 0]


@pytest.mark.parametrize("values, active, current, longest", [
    ([1, 1, 1], 3, 3, 3),
    ([1, 1, 0], 2, 2, 2),           # an empty today keeps the streak
    ([1, 0, 0], 1, 0, 1),           # an empty yesterday ends it
    ([1, 1, 1, 0, 1], 4, 1, 3),
    ([0, 0, 0], 0, 0, 0),
    ([1, None, 1], 2, 2, 2),        # unknown neither extends nor breaks
    ([1, 1, None, None], 2, 2, 2),
])
def test_streaks(values, active, current, longest):
    got = activity.stats(series(date(2026, 6, 10), values))
    assert (got.active_days, got.current_streak, got.longest_streak) == (active, current, longest)


def test_streak_crosses_new_year_and_leap_day():
    assert activity.stats(series(date(2026, 1, 2), [1] * 5)).current_streak == 5
    leap = series(date(2028, 3, 1), [1] * 3)
    assert date(2028, 2, 29) in leap
    assert activity.stats(leap).current_streak == 3
