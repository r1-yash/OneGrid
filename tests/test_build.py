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


GREENS, ORANGES = ["g1", "g2", "g3", "g4"], ["o1", "o2", "o3", "o4"]


@pytest.mark.parametrize("levels, colours, dashed", [
    ([2, 0], ["g2"], False),
    ([0, 3], ["o3"], False),
    ([2, 3], ["g2", "o3"], False),       # both sources split the cell
    ([2, None], ["g2"], True),           # half known, half unknown
    ([None, 0], [], True),
    ([0, 0], [render.THEMES["light"]["empty"]], False),
])
def test_a_day_shows_every_active_source(levels, colours, dashed):
    day = ET.fromstring(f"<g>{render._day(0, 0, levels, [GREENS, ORANGES], render.THEMES['light'])}</g>")
    assert [e.get("fill") for e in day if e.get("fill") != "none"] == colours
    assert any(e.get("stroke-dasharray") for e in day) == dashed
