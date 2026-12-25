"""Draw the heatmap as a self-contained SVG string."""
from datetime import timedelta
from html import escape

CELL, STEP = 11, 14
LEFT, RIGHT = 48, 20
GRID_HEIGHT = 7 * STEP
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

THEMES = {
    "light": {"bg": "#ffffff", "border": "#d1d9e0", "text": "#1f2328", "muted": "#59636e",
              "empty": "#ebedf0", "unknown": "#818b98"},
    "dark": {"bg": "#0d1117", "border": "#3d444d", "text": "#f0f6fc", "muted": "#9198a1",
             "empty": "#171c23", "unknown": "#656c76"},
}


def plural(n, word):
    return f"{n:,} {word}" if n != 1 else f"{n} {word.removesuffix('s')}"


def _text(x, y, content, cls="", anchor="start"):
    cls = f' class="{cls}"' if cls else ""
    anchor = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return f'<text x="{x}" y="{y}"{cls}{anchor}>{escape(content)}</text>'


def _cell(x, y, level, colours, theme):
    if level is None:
        return (f'<rect x="{x + .5}" y="{y + .5}" width="{CELL - 1}" height="{CELL - 1}" rx="2" '
                f'fill="none" stroke="{theme["unknown"]}" stroke-dasharray="2 2"/>')
    fill = colours[level - 1] if level else theme["empty"]
    return f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{fill}"/>'


def _half(x, y, colour):
    """The lower-right half of a cell, cut along the diagonal."""
    far = CELL - 2
    return (f'<path d="M{x + CELL - .6} {y + .6}A2 2 0 0 1 {x + CELL} {y + 2}V{y + far}'
            f'A2 2 0 0 1 {x + far} {y + CELL}H{x + 2}A2 2 0 0 1 {x + .6} {y + CELL - .6}Z" '
            f'fill="{colour}"/>')


def _day(x, y, levels, palettes, theme):
    """Draw one day from each source's level.

    One active source fills the cell and two split it. With three or more, the
    two highest levels are shown. A dashed half means a source is unknown.
    """
    active = [i for i, v in enumerate(levels) if v]
    top = sorted(sorted(active, key=lambda i: -levels[i])[:2])
    fills = [palettes[i][levels[i] - 1] for i in top]
    if not fills:
        return _cell(x, y, None if None in levels else 0, [], theme)
    if len(fills) == 1 and None in levels:
        return _cell(x, y, None, [], theme) + _half(x, y, fills[0])
    cell = f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{fills[0]}"/>'
    return cell + (_half(x, y, fills[1]) if len(fills) == 2 else "")


def _grid(all_levels, top, palettes, theme):
    start = min(all_levels[0])
    parts = [_text(LEFT - 8, top + row * STEP + 9, name, "s", "end")
             for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri"))]
    for d in sorted(all_levels[0]):
        week, row = divmod((d - start).days, 7)
        parts.append(_day(LEFT + week * STEP, top + row * STEP,
                          [levels[d] for levels in all_levels], palettes, theme))
    return parts


def _months(levels, y):
    """Label the first week column of each month, skipping ones that would collide."""
    start, end = min(levels), max(levels)
    weeks = (end - start).days // 7 + 1
    marks = []
    for week in range(weeks):
        sunday = start + timedelta(weeks=week)
        if week == 0 or sunday.month != (sunday - timedelta(weeks=1)).month:
            marks.append((week, sunday.strftime("%b")))
    if len(marks) > 1 and marks[1][0] - marks[0][0] < 3:
        marks.pop(0)
    return [_text(LEFT + week * STEP, y, name, "s") for week, name in marks if week <= weeks - 2]


def _legend(right, y, labels, colours, theme):
    """Lay the legend out right to left, ending at `right`. Returns its left edge too."""
    parts, x = [], right
    for level in range(4, -1, -1):
        x -= round(len(labels[level]) * 6.2)
        parts.append(_text(x, y, labels[level], "s"))
        x -= CELL + 4
        parts.append(_cell(x, y - 9, level, colours, theme))
        x -= 10
    return parts, x


def _document(width, height, title, description, theme, parts):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d">',
        f'<title id="t">{escape(title)}</title>',
        f'<desc id="d">{escape(description)}</desc>',
        f'<style>text{{font:12px {FONT};fill:{theme["text"]}}}'
        f'.s{{font-size:11px;fill:{theme["muted"]}}}.m{{fill:{theme["muted"]}}}'
        '.h{font-size:14px;font-weight:600}.b{font-weight:600}.n{font-size:22px;font-weight:600}</style>',
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="6" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>',
        *parts,
        "</svg>",
    ]) + "\n"


def _width(levels):
    weeks = (max(levels) - min(levels)).days // 7 + 1
    return LEFT + weeks * STEP - (STEP - CELL) + RIGHT


def _ranges(thresholds):
    """Legend text such as 0, 1, 2–3, 4–6, 7+."""
    out = ["0" if thresholds[0] == 1 else f"0–{thresholds[0] - 1}"]
    for low, after in zip(thresholds, thresholds[1:]):
        out.append(str(low) if after == low + 1 else f"{low}–{after - 1}")
    return out + [f"{thresholds[-1]}+"]


def heatmap(blocks, stats, mode):
    """Draw every source in one grid, with a key row per source below it.

    blocks: list of (source config, levels, active days, total count).
    """
    theme = THEMES[mode]
    palettes = [getattr(source.palette, mode) for source, *_ in blocks]
    all_levels = [levels for _, levels, *_ in blocks]
    labels = [source.label for source, *_ in blocks]
    width = _width(all_levels[0])

    parts = []
    figures = [(f"{stats.active_days:,}", "active days", 20),
               (plural(stats.current_streak, "days"), "current streak", 140),
               (plural(stats.longest_streak, "days"), "longest streak", 270)]
    for value, label, x in figures:
        parts += [_text(x, 36, value, "n"), _text(x, 54, label, "m")]
    parts.append(_text(width - RIGHT, 34, " + ".join(labels), "h", "end"))
    parts.append(_text(width - RIGHT, 54, "last 53 weeks", "m", "end"))

    top = 98
    parts += _months(all_levels[0], top - 8)
    parts += _grid(all_levels, top, palettes, theme)

    y = top + GRID_HEIGHT + 28
    summary = [f"{plural(stats.active_days, 'active days')} in the last 53 weeks. "
               f"Current streak {plural(stats.current_streak, 'days')}, "
               f"longest streak {plural(stats.longest_streak, 'days')}."]
    for (source, _, active, total), colours in zip(blocks, palettes):
        counts = f"{plural(active, 'active days')} · {plural(total, source.unit)}"
        parts.append(_cell(20, y - 9, 3, colours, theme))
        parts.append(f'<text x="38" y="{y}"><tspan class="b">{escape(source.label)}</tspan>'
                     f'<tspan class="m" dx="8">{escape(counts)}</tspan></text>')
        legend, x = _legend(width - RIGHT, y, _ranges(source.thresholds), colours, theme)
        parts += legend
        parts.append(_text(x - 2, y, f"{source.unit.capitalize()} per day", "s", "end"))
        summary.append(f"{source.label}: {counts}.")
        y += 22

    if len(blocks) > 1:
        both = sum(1 for d in all_levels[0] if sum(bool(v[d]) for v in all_levels) > 1)
        name = "Both" if len(blocks) == 2 else "Two or more"
        parts.append(_day(20, y - 9, [3, 3], palettes, theme))
        parts.append(f'<text x="38" y="{y}"><tspan class="b">{name}</tspan>'
                     f'<tspan class="m" dx="8">{plural(both, "days")}</tspan></text>')
        summary.append(f"{name}: {plural(both, 'days')}.")
    if any(None in levels.values() for levels in all_levels):
        parts += [_text(width - RIGHT, y, "No data yet", "s", "end"),
                  _cell(width - RIGHT - 78, y - 9, None, [], theme)]
    return _document(width, y + 18, f"{' and '.join(labels)} activity", " ".join(summary), theme, parts)
