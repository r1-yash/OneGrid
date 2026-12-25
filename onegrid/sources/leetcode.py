"""LeetCode submissions, from the unofficial GraphQL endpoint the site uses.

LeetCode returns daily totals keyed by midnight UTC, so its dates are UTC dates.
The totals can't be moved to another timezone because the time of each
submission is not included.
"""
import json
from datetime import datetime, timezone

from ..graphql import SourceError, post

URL = "https://leetcode.com/graphql"
QUERY = """
query($username: String!, $year: Int) {
  matchedUser(username: $username) {
    userCalendar(year: $year) { submissionCalendar }
  }
}"""


def fetch(username, start, end):
    days = {}
    # 53 weeks can touch three calendar years, for example on 1 January 2027.
    for year in range(start.year, end.year + 1):
        days.update(parse(post(URL, QUERY, {"username": username, "year": year})))
    return days


def parse(data):
    if not data.get("matchedUser"):
        raise SourceError("LeetCode user not found")
    calendar = (data["matchedUser"].get("userCalendar") or {}).get("submissionCalendar")
    if calendar is None:
        raise SourceError("LeetCode returned no calendar")
    return {
        datetime.fromtimestamp(int(stamp), timezone.utc).date(): count
        for stamp, count in json.loads(calendar).items()
    }
