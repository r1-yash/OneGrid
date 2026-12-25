import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

import pytest

from onegrid import __main__ as app
from onegrid import config, render, store

CONFIG = config.load(Path(__file__).parent / "fixtures/config.toml")
TODAY = date(2026, 12, 25)
FILES = ["combined-dark.svg", "combined-light.svg"]


@pytest.fixture
def feed(monkeypatch):
    """Serve fake activity. A source mapped to an exception fails."""
    data = {"github": {TODAY - timedelta(days=1): 3}, "leetcode": {TODAY - timedelta(days=2): 5}}

    def fetch(name, username, start, end):
        if isinstance(data[name], Exception):
            raise data[name]
        return data[name]

    monkeypatch.setattr(app.sources, "fetch", fetch)
    return data


def svgs(folder):
    return {p.name: p.read_text() for p in sorted(folder.glob("*.svg"))}


def test_writes_valid_svgs_without_external_assets(tmp_path, feed):
    assert app.build(CONFIG, tmp_path, TODAY)
    out = svgs(tmp_path)
    assert list(out) == FILES
    for text in out.values():
        ET.fromstring(text)
        assert "href" not in text and "url(" not in text and "<script" not in text
        assert "No data yet" not in text
    assert "5 submissions" in out["combined-light.svg"]


def test_same_data_gives_identical_files(tmp_path, feed):
    app.build(CONFIG, tmp_path, TODAY)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    app.build(CONFIG, tmp_path, TODAY)
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}


def test_failed_source_keeps_its_last_good_data_and_is_reported(tmp_path, feed, capsys):
    app.build(CONFIG, tmp_path, TODAY)
    saved = (tmp_path / "data/leetcode.json").read_text()
    feed["leetcode"] = RuntimeError("blocked")
    assert app.build(CONFIG, tmp_path, TODAY + timedelta(days=1))
    assert (tmp_path / "data/leetcode.json").read_text() == saved
    text = svgs(tmp_path)["combined-light.svg"]
    assert "5 submissions" in text and "No data yet" in text
    assert "::warning title=OneGrid::LeetCode failed" in capsys.readouterr().out


def test_suspiciously_empty_result_does_not_replace_good_data(tmp_path, feed):
    app.build(CONFIG, tmp_path, TODAY)
    feed["leetcode"] = {}
    app.build(CONFIG, tmp_path, TODAY + timedelta(days=1))
    assert store.load(tmp_path, "leetcode", "someone").fetched_on == TODAY


def test_run_fails_after_several_stale_days_but_still_draws(tmp_path, feed):
    app.build(CONFIG, tmp_path, TODAY)
    before = svgs(tmp_path)
    feed["github"] = RuntimeError("down")
    assert app.build(CONFIG, tmp_path, TODAY + timedelta(days=2))
    assert not app.build(CONFIG, tmp_path, TODAY + timedelta(days=3))
    assert svgs(tmp_path) != before


def test_draws_nothing_if_a_source_was_never_fetched(tmp_path, feed):
    feed["leetcode"] = RuntimeError("blocked")
    assert not app.build(CONFIG, tmp_path, TODAY)
    assert svgs(tmp_path) == {}


def test_saved_data_for_another_username_is_ignored(tmp_path):
    store.save(tmp_path, "github", "a", store.Snapshot(TODAY, {TODAY: 1}))
    assert store.load(tmp_path, "github", "a").days == {TODAY: 1}
    assert store.load(tmp_path, "github", "b") is None


def day(levels):
    svg = render._day(0, 0, levels, ["gh", "lc"], render.THEMES["light"])
    return list(ET.fromstring(f"<g>{svg}</g>"))


def radius(shape):
    """The radius of a circle, or of a half dot's arc."""
    return float(shape.get("r") or shape.get("d").split("A")[1].split()[0])


@pytest.mark.parametrize("levels, colours, rings", [
    ([2, 0], ["gh"], 0),
    ([0, 3], ["lc"], 0),
    ([2, 3], ["gh", "lc"], 0),         # both sources split the dot
    ([2, None], ["gh"], 1),            # half known, half unknown
    ([None, 2], ["lc"], 1),
    ([None, 0], [], 1),
    ([0, 0], [render.THEMES["light"]["empty"]], 0),
])
def test_a_day_shows_every_active_source(levels, colours, rings):
    shapes = day(levels)
    assert [e.get("fill") for e in shapes if e.get("fill") != "none"] == colours
    assert sum(e.get("stroke") is not None for e in shapes) == rings


def test_higher_levels_are_bigger_and_brighter():
    dots = [day([level, 0])[0] for level in range(5)]
    sizes = [radius(e) for e in dots]
    glow = [float(e.get("fill-opacity", 1)) for e in dots[1:]]
    assert sizes == sorted(set(sizes)) and glow == sorted(set(glow))


def test_halves_of_a_split_day_keep_their_own_size():
    left, right = day([1, 4])
    assert radius(left) == radius(day([1, 0])[0])
    assert radius(right) == radius(day([0, 4])[0])


def test_figures_are_shapes_and_not_text(tmp_path, feed):
    app.build(CONFIG, tmp_path, TODAY)
    for text in svgs(tmp_path).values():
        labels = [e.text for e in ET.fromstring(text).iter("{http://www.w3.org/2000/svg}text")]
        assert "ACTIVE DAYS" in labels
        assert not any(c.isdigit() for label in labels for c in label)


def test_everything_is_visible_without_animation(tmp_path, feed):
    app.build(CONFIG, tmp_path, TODAY)
    for text in svgs(tmp_path).values():
        style = text.split("<style>")[1].split("</style>")[0]
        still, motion = style.split("@media (prefers-reduced-motion:no-preference)")
        assert "animation" not in still and "@keyframes" not in still
        assert "animation" in motion and "infinite" not in motion
        # The wave only moves dots, so a frame frozen at any point shows them all.
        assert "opacity" not in style and "scale" not in style and "visibility" not in text


@pytest.mark.parametrize("colour", ['["#111111", "#222222", "#333333", "#444444"]', '"blue"'])
def test_a_source_needs_one_hex_colour_per_theme(tmp_path, colour):
    text = (Path(__file__).parent / "fixtures/config.toml").read_text()
    path = tmp_path / "config.toml"
    path.write_text(text.replace('"#111113"', colour))
    with pytest.raises(ValueError, match="github: light must be one colour"):
        config.load(path)
