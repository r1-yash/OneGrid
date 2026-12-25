import io
import json
import urllib.error
from datetime import date
from pathlib import Path

import pytest

from onegrid import graphql, sources
from onegrid.graphql import SourceError
from onegrid.sources import github, leetcode

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


def test_github_parses_a_saved_response():
    days = github.parse(fixture("github"))
    assert days[date(2026, 12, 15)] == 30
    assert days[date(2026, 12, 22)] == 1
    assert days[date(2026, 12, 24)] == 0


def test_leetcode_parses_a_saved_response_as_utc_dates():
    assert leetcode.parse(fixture("leetcode_2025"))[date(2025, 12, 26)] == 2
    assert leetcode.parse(fixture("leetcode_2026"))[date(2026, 1, 3)] == 2


def test_leetcode_fetches_and_merges_every_year_in_the_window(monkeypatch):
    asked = []

    def fake_post(url, query, variables):
        asked.append(variables["year"])
        if variables["year"] == 2027:
            return {"matchedUser": {"userCalendar": {"submissionCalendar": "{}"}}}
        return fixture(f"leetcode_{variables['year']}")

    monkeypatch.setattr(leetcode, "post", fake_post)
    days = sources.fetch("leetcode", "someone", date(2025, 12, 26), date(2027, 1, 1))
    assert asked == [2025, 2026, 2027]
    assert min(days) == date(2025, 12, 26)      # earlier December days are trimmed
    assert date(2026, 1, 3) in days


@pytest.mark.parametrize("parse, data", [
    (github.parse, {"user": None}),
    (leetcode.parse, {"matchedUser": None}),
    (leetcode.parse, {"matchedUser": {"userCalendar": None}}),
])
def test_missing_data_is_an_error_not_zero_activity(parse, data):
    with pytest.raises(SourceError):
        parse(data)


@pytest.mark.parametrize("body", [
    b'{"errors": [{"message": "nope"}], "data": null}',
    b'{"data": null}',
    b"<html>Just a moment...</html>",
])
def test_bad_body_with_http_200_is_an_error(monkeypatch, body):
    monkeypatch.setattr(graphql.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body))
    with pytest.raises(SourceError):
        graphql.post("https://example.test", "", {})


@pytest.mark.parametrize("code, attempts", [(403, 1), (429, 1), (502, 3)])
def test_only_server_errors_are_retried(monkeypatch, code, attempts):
    calls = []

    def fail(request, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(request.full_url, code, "", {}, io.BytesIO())

    monkeypatch.setattr(graphql.urllib.request, "urlopen", fail)
    monkeypatch.setattr(graphql.time, "sleep", lambda s: None)
    with pytest.raises(SourceError) as error:
        graphql.post("https://example.test", "", {}, {"Authorization": "Bearer secret"})
    assert len(calls) == attempts
    assert "secret" not in str(error.value)
