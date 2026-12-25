"""GitHub contributions, from the official GraphQL API.

Dates are the ones on the GitHub profile graph. Commits count on the date in
the commit's own timezone.
"""
import os
from datetime import date

from ..graphql import SourceError, post

URL = "https://api.github.com/graphql"
QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def fetch(username, start, end):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SourceError("GITHUB_TOKEN is not set")
    data = post(
        URL,
        QUERY,
        {"login": username, "from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z"},
        {"Authorization": f"Bearer {token}"},
    )
    return parse(data)


def parse(data):
    if not data.get("user"):
        raise SourceError("GitHub user not found")
    weeks = data["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = {
        date.fromisoformat(day["date"]): day["contributionCount"]
        for week in weeks
        for day in week["contributionDays"]
    }
    if not days:
        raise SourceError("GitHub returned an empty calendar")
    return days
