"""Draw the heatmaps as self-contained SVG strings."""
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


def _grid(levels, top, colours, theme):
    start = min(levels)
    parts = [_text(LEFT - 8, top + row * STEP + 9, name, "s", "end")
             for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri"))]
    for d, level in sorted(levels.items()):
        week, row = divmod((d - start).days, 7)
        parts.append(_cell(LEFT + week * STEP, top + row * STEP, level, colours, theme))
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


def _legend(right, y, labels, colours, theme, unknown):
    """Lay the legend out right to left, ending at `right`."""
    items = [(0, labels[0])] + [(i, labels[i]) for i in range(1, 5)]
    if unknown:
        items.insert(0, (None, "No data yet"))
    parts, x = [], right
    for level, label in reversed(items):
        if label:
            x -= round(len(label) * 6.2)
            parts.append(_text(x, y, label, "s"))
            x -= 4
        x -= CELL
        parts.append(_cell(x, y - 9, level, colours, theme))
        x -= 10 if label else STEP - CELL
    return parts, x


def _document(width, height, title, description, theme, parts):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d">',
        f'<title id="t">{escape(title)}</title>',
        f'<desc id="d">{escape(description)}</desc>',
        f'<style>text{{font:12px {FONT};fill:{theme["text"]}}}'
        f'.s{{font-size:11px;fill:{theme["muted"]}}}.m{{fill:{theme["muted"]}}}'
        '.h{font-size:14px;font-weight:600}.n{font-size:22px;font-weight:600}</style>',
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="6" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>',
        *parts,
        "</svg>",
    ]) + "\n"


def _width(levels):
    weeks = (max(levels) - min(levels)).days // 7 + 1
    return LEFT + weeks * STEP - (STEP - CELL) + RIGHT


def combined(levels, stats, labels, palette, mode):
    theme, colours = THEMES[mode], getattr(palette, mode)
    width = _width(levels)
    parts = []
    figures = [(stats.active_days, "active days", 20),
               (stats.current_streak, "current streak", 140),
               (stats.longest_streak, "longest streak", 270)]
    for value, label, x in figures:
        shown = f"{value:,}" if label == "active days" else plural(value, "days")
        parts += [_text(x, 36, shown, "n"), _text(x, 54, label, "m")]
    parts.append(_text(width - RIGHT, 34, " + ".join(labels), "h", "end"))
    parts.append(_text(width - RIGHT, 54, "last 53 weeks", "m", "end"))
    top = 98
    parts += _months(levels, top - 8)
    parts += _grid(levels, top, colours, theme)
    y = top + GRID_HEIGHT + 18
    parts.append(_text(width - RIGHT, y, "More", "s", "end"))
    legend, x = _legend(width - RIGHT - 32, y, [""] * 5, colours, theme, False)
    parts += legend
    parts.append(_text(x - 3, y, "Less", "s", "end"))
    if None in levels.values():
        parts += [_cell(LEFT, y - 9, None, colours, theme), _text(LEFT + 15, y, "No data yet", "s")]
    summary = (f"{plural(stats.active_days, 'active days')} in the last 53 weeks. "
               f"Current streak {plural(stats.current_streak, 'days')}, "
               f"longest streak {plural(stats.longest_streak, 'days')}.")
    return _document(width, y + 18, f"{' and '.join(labels)} activity", summary, theme, parts)


def _ranges(thresholds):
    """Legend text such as 0, 1, 2–3, 4–6, 7+."""
    out = ["0" if thresholds[0] == 1 else f"0–{thresholds[0] - 1}"]
    for low, after in zip(thresholds, thresholds[1:]):
        out.append(str(low) if after == low + 1 else f"{low}–{after - 1}")
    return out + [f"{thresholds[-1]}+"]


def breakdown(blocks, mode):
    """Draw one aligned heatmap per source.

    blocks: list of (source config, levels, active days, total count).
    """
    theme = THEMES[mode]
    width = _width(blocks[0][1])
    parts, summary, y = [], [], 30
    for source, levels, active, total in blocks:
        colours = getattr(source.palette, mode)
        parts.append(f'<text x="20" y="{y}"><tspan class="h">{escape(source.label)}</tspan>'
                     f'<tspan class="m" dx="8">{plural(active, "active days")} · '
                     f'{escape(plural(total, source.unit))}</tspan></text>')
        legend, x = _legend(width - RIGHT, y, _ranges(source.thresholds), colours, theme,
                            None in levels.values())
        parts += legend
        parts.append(_text(x - 2, y, f"{source.unit.capitalize()} per day", "s", "end"))
        top = y + 38
        parts += _months(levels, top - 8)
        parts += _grid(levels, top, colours, theme)
        summary.append(f"{source.label}: {plural(active, 'active days')}, {plural(total, source.unit)}.")
        y = top + GRID_HEIGHT + 36
    title = f"Activity by source: {', '.join(b[0].label for b in blocks)}"
    return _document(width, y - 36 + 14, title, " ".join(summary), theme, parts)
