"""Turn daily counts into levels, a combined view and streaks. No I/O here.

A level is 0 (no activity) to 4, or None when it is unknown because a source
has not been fetched since that day.
"""
from dataclasses import dataclass
from datetime import timedelta

WEEKS = 53


def window(today):
    """The Sunday that starts the first of 53 week columns, and today."""
    days_since_sunday = (today.weekday() + 1) % 7
    return today - timedelta(days=days_since_sunday, weeks=WEEKS - 1), today


def dates(start, end):
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def level(count, thresholds):
    return sum(count >= t for t in thresholds)


def source_levels(snapshot, thresholds, start, end):
    """Levels for one source. Stale data gives unknown days, not empty ones.

    The day of an old fetch was only partly over, so an empty value there is
    unknown too.
    """
    stale = snapshot.fetched_on < end
    levels = {}
    for d in dates(start, end):
        count = snapshot.days.get(d, 0)
        unknown = count == 0 and stale and d >= snapshot.fetched_on
        levels[d] = None if unknown else level(count, thresholds)
    return levels


def combine(all_levels):
    """Take the highest level per day.

    Activity in any source settles that the day was active. Otherwise the day
    is only empty if every source is known to be empty.
    """
    combined = {}
    for d in all_levels[0]:
        values = [levels[d] for levels in all_levels]
        best = max((v for v in values if v is not None), default=0)
        combined[d] = None if best == 0 and None in values else best
    return combined


@dataclass(frozen=True)
class Stats:
    active_days: int
    current_streak: int
    longest_streak: int


def stats(levels):
    """Count active days and streaks. Unknown days neither extend nor break a streak."""
    days = sorted(levels)
    run = longest = 0
    for d in days:
        if levels[d] is None:
            continue
        if levels[d] == 0:
            # Today isn't over, so an empty today doesn't end the streak.
            if d != days[-1]:
                run = 0
            continue
        run += 1
        longest = max(longest, run)
    return Stats(sum(1 for v in levels.values() if v), run, longest)
