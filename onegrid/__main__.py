"""Fetch every source, then write the SVGs and last good data to a folder.

Exit code 1 means something needs attention: either nothing could be drawn, or
a source has been failing for several days. Files are written in the second case.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from . import activity, config, render, sources, store

MAX_STALE_DAYS = 3


def warn(message):
    # GitHub Actions shows ::warning:: lines on the run's summary page.
    print(f"::warning title=OneGrid::{' '.join(message.split())}")


def refresh(source, folder, start, end):
    """Return fresh data for a source, or its last good data if the fetch fails."""
    saved = store.load(folder, source.name, source.username)
    try:
        days = sources.fetch(source.name, source.username, start, end)
        if not days and saved and any(d >= start for d in saved.days):
            raise ValueError("returned no activity, but earlier data had some")
    except Exception as e:  # any bug or outage in one source must not stop the others
        if saved is None:
            warn(f"{source.label} failed and there is no saved data: {type(e).__name__}: {e}")
        else:
            warn(f"{source.label} failed, using data from {saved.fetched_on}: {type(e).__name__}: {e}")
        return saved
    snapshot = store.Snapshot(end, days)
    store.save(folder, source.name, source.username, snapshot)
    print(f"{source.label}: {len(days)} active days, {sum(days.values())} {source.unit}")
    return snapshot


def build(cfg, folder, today):
    """Write all output files. Returns True if every source is healthy."""
    start, end = activity.window(today)
    snapshots = [refresh(s, folder, start, end) for s in cfg.sources]
    if None in snapshots:
        print("::error title=OneGrid::Nothing drawn, because a source has never been fetched")
        return False

    blocks = []
    for source, snap in zip(cfg.sources, snapshots):
        levels = activity.source_levels(snap, source.thresholds, start, end)
        counts = [n for d, n in snap.days.items() if start <= d <= end]
        blocks.append((source, levels, len(counts), sum(counts)))
    combined = activity.combine([b[1] for b in blocks])
    stats = activity.stats(combined)
    print(f"Combined: {stats}")

    labels = [s.label for s in cfg.sources]
    for mode in render.THEMES:
        (folder / f"combined-{mode}.svg").write_text(
            render.combined(combined, stats, labels, cfg.combined, mode))
        (folder / f"breakdown-{mode}.svg").write_text(render.breakdown(blocks, mode))

    healthy = True
    for source, snap in zip(cfg.sources, snapshots):
        age = (end - snap.fetched_on).days
        if age >= MAX_STALE_DAYS:
            print(f"::error title=OneGrid::{source.label} has not been fetched for {age} days")
            healthy = False
    return healthy


def main():
    parser = argparse.ArgumentParser(prog="onegrid")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    args = parser.parse_args()
    cfg = config.load(args.config)
    args.output.mkdir(parents=True, exist_ok=True)
    today = datetime.now(cfg.timezone).date()
    sys.exit(0 if build(cfg, args.output, today) else 1)


if __name__ == "__main__":
    main()
