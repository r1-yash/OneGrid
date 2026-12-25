"""Draw the heatmap as a self-contained SVG string."""
from datetime import timedelta
from html import escape

from .activity import WEEKS

WIDTH, GAP, PAD = 840, 12, 22
CELL = 15
LEFT = (WIDTH - WEEKS * CELL) / 2
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

# By level, from 0 to 4. Radii are in cells. These match the Stats section of r1-yash.github.io.
RADIUS = [.09, .2, .28, .35, .42]
GLOW = [1, .55, .72, .87, 1]
RING = .16       # radius of a day with no data yet
SPLIT = .55      # distance from the middle of a split dot to each half, in pixels

THEMES = {
    "light": {"bg": "#ffffff", "border": "#dcdce1", "text": "#111113", "muted": "#66666e",
              "empty": "#c4c4ca", "unknown": "#85858d"},
    "dark": {"bg": "#0a0a0b", "border": "#2c2c31", "text": "#f4f4f5", "muted": "#8e8e96",
             "empty": "#3a3a40", "unknown": "#77777f"},
}

# A 5x7 dot font for the figures. "#" is a lit cell.
DIGITS = {
    "0": ".###.|#...#|#...#|#...#|#...#|#...#|.###.",
    "1": "..#..|.##..|..#..|..#..|..#..|..#..|.###.",
    "2": ".###.|#...#|....#|..##.|.#...|#....|#####",
    "3": ".###.|#...#|....#|..##.|....#|#...#|.###.",
    "4": "...#.|..##.|.#.#.|#..#.|#####|...#.|...#.",
    "5": "#####|#....|####.|....#|....#|#...#|.###.",
    "6": ".###.|#....|#....|####.|#...#|#...#|.###.",
    "7": "#####|....#|...#.|..#..|..#..|..#..|..#..",
    "8": ".###.|#...#|#...#|.###.|#...#|#...#|.###.",
    "9": ".###.|#...#|#...#|.####|....#|....#|.###.",
}
DIGIT_CELL = 5


def plural(n, word):
    return f"{n:,} {word}" if n != 1 else f"{n} {word.removesuffix('s')}"


def _n(value):
    """A coordinate without floating point noise or trailing zeros."""
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _text(x, y, content, cls=""):
    cls = f' class="{cls}"' if cls else ""
    return f'<text x="{_n(x)}" y="{_n(y)}"{cls}>{escape(content)}</text>'


def _panel(x, y, width, height, theme):
    return (f'<rect x="{x + .5}" y="{y + .5}" width="{width - 1}" height="{height - 1}" '
            f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>')


def _number(x, y, value):
    """Draw a number in dots. Each lit cell is a 2x2 block of them."""
    half = DIGIT_CELL / 2
    dots = []
    for i, digit in enumerate(str(value)):
        for row, line in enumerate(DIGITS[digit].split("|")):
            for col, lit in enumerate(line):
                if lit == "#":
                    dots += [f"M{_n(x + (i * 6 + col) * DIGIT_CELL + (k % 2 + .5) * half)} "
                             f"{_n(y + row * DIGIT_CELL + (k // 2 + .5) * half)}h0" for k in range(4)]
    return f'<path class="d" d="{"".join(dots)}"/>'


def _dot(x, y, radius, paint, side=0):
    """A round dot centred on x, y, or only its left (-1) or right (1) half."""
    r = _n(radius * CELL)
    if not side:
        return f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{r}" {paint}/>'
    x = _n(x + side * SPLIT)
    return (f'<path d="M{x} {_n(y - radius * CELL)}A{r} {r} 0 0 {int(side > 0)} '
            f'{x} {_n(y + radius * CELL)}Z" {paint}/>')


def _day(x, y, levels, colours, theme):
    """Draw one day from each source's level, centred on x, y.

    One active source gets a whole dot and two split it, each half with its own
    size. With three or more, the two highest levels are shown. A ring means no
    data yet, and half a ring means that only one of the sources is unknown.
    """
    ring = f'fill="none" stroke="{theme["unknown"]}"'
    active = [i for i, v in enumerate(levels) if v]
    top = sorted(sorted(active, key=lambda i: -levels[i])[:2])
    if not top:
        if None in levels:
            return _dot(x, y, RING, ring)
        return _dot(x, y, RADIUS[0], f'fill="{theme["empty"]}"')

    def lit(i, side=0):
        glow = GLOW[levels[i]]
        paint = f'fill="{colours[i]}"' + (f' fill-opacity="{glow}"' if glow < 1 else "")
        return _dot(x, y, RADIUS[levels[i]], paint, side)

    if len(top) == 2:
        return lit(top[0], -1) + lit(top[1], 1)
    if None in levels:
        side = -1 if top[0] < levels.index(None) else 1
        return lit(top[0], side) + _dot(x, y, RING, ring, -side)
    return lit(top[0])


def _grid(all_levels, top, colours, theme):
    """One group per week, so that the wave can cross them in order."""
    start = min(all_levels[0])
    weeks = {}
    for d in sorted(all_levels[0]):
        week, row = divmod((d - start).days, 7)
        weeks.setdefault(week, []).append(
            _day(LEFT + (week + .5) * CELL, top + (row + .5) * CELL,
                 [levels[d] for levels in all_levels], colours, theme))
    return [f'<g class="w" style="animation-delay:{200 + week * 28}ms">{"".join(days)}</g>'
            for week, days in weeks.items()]


def _months(levels, y):
    """Label the first week column of each month, skipping ones that would collide."""
    start, end = min(levels), max(levels)
    weeks = (end - start).days // 7 + 1
    marks = []
    for week in range(weeks):
        sunday = start + timedelta(weeks=week)
        if week == 0 or sunday.month != (sunday - timedelta(weeks=1)).month:
            marks.append((week, sunday.strftime("%b")))
    if len(marks) > 1 and marks[1][0] - marks[0][0] < 2:
        marks.pop(0)
    return [_text(LEFT + week * CELL + 2, y, name) for week, name in marks if week <= weeks - 2]


def _legend(y, items):
    """Lay out (dot drawing function, label) pairs from the left."""
    parts, x = [], LEFT + CELL / 2
    for draw, label in items:
        parts += [draw(x, y), _text(x + 13, y + 4, label, "k")]
        x += 13 + len(label) * 7.3 + 28
    return parts


def _document(height, title, description, theme, parts):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img" aria-labelledby="t d">',
        f'<title id="t">{escape(title)}</title>',
        f'<desc id="d">{escape(description)}</desc>',
        f'<style>text{{font:12px {FONT};fill:{theme["muted"]}}}'
        f'.l{{font-size:11px;letter-spacing:1.4px}}.k{{fill:{theme["text"]}}}'
        f'.d{{fill:none;stroke:{theme["text"]};stroke-width:2;stroke-linecap:round}}'
        # The wave only moves dots that are already drawn, so nothing depends on it.
        '@media (prefers-reduced-motion:no-preference){.w{animation:wave .7s ease-in-out}'
        '@keyframes wave{40%{transform:translateY(-4px)}}}</style>',
        *parts,
        "</svg>",
    ]) + "\n"


def heatmap(blocks, stats, mode):
    """Draw the three figures, then every source in one grid with a legend.

    blocks: list of (source config, levels, active days, total count).
    """
    theme = THEMES[mode]
    colours = [getattr(source.palette, mode) for source, *_ in blocks]
    all_levels = [levels for _, levels, *_ in blocks]
    labels = [source.label for source, *_ in blocks]

    parts = []
    figures = [(stats.active_days, "active days"),
               (stats.current_streak, "current streak, days"),
               (stats.longest_streak, "longest streak, days")]
    width, height = (WIDTH - 2 * GAP) // 3, 98
    for i, (value, label) in enumerate(figures):
        x = i * (width + GAP)
        parts += [_panel(x, 0, width, height, theme), _number(x + PAD, 22, value),
                  _text(x + PAD, 80, label.upper(), "l")]

    panel = height + GAP
    grid = panel + 44
    line = grid + 7 * CELL + 18
    bottom = line + 40
    parts.append(_panel(0, panel, WIDTH, bottom - panel, theme))
    parts += _months(all_levels[0], grid - 11)
    parts += _grid(all_levels, grid, colours, theme)
    parts.append(f'<path d="M1 {line + .5}H{WIDTH - 1}" stroke="{theme["border"]}"/>')

    def key(levels):
        return lambda x, y: _day(x, y, levels, colours, theme)

    count = len(blocks)
    items = [(key([4 if j == i else 0 for j in range(count)]), label) for i, label in enumerate(labels)]
    summary = [f"{plural(stats.active_days, 'active days')} in the last {WEEKS} weeks. "
               f"Current streak {plural(stats.current_streak, 'days')}, "
               f"longest streak {plural(stats.longest_streak, 'days')}."]
    summary += [f"{source.label}: {plural(active, 'active days')}, {plural(total, source.unit)}."
                for source, _, active, total in blocks]
    if count > 1:
        both = sum(1 for d in all_levels[0] if sum(bool(v[d]) for v in all_levels) > 1)
        name = "Both" if count == 2 else "Two or more"
        items.append((key([4] * count), name))
        summary.append(f"{name}: {plural(both, 'days')}.")
    if any(None in levels.values() for levels in all_levels):
        items.append((key([None] * count), "No data yet"))
    parts += _legend(line + 20.5, items)
    return _document(bottom, f"{' and '.join(labels)} activity", " ".join(summary), theme, parts)
