"""Step 1 probe: fetch raw daily counts from each source and print them.

Usage: python probe/fetch.py [github|leetcode]...
Needs GITHUB_TOKEN in the environment for the github probe. Never prints it.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

GITHUB_USER = "r1-yash"
LEETCODE_USER = "maybe_yashh"
UTC = timezone.utc


def post(url, query, variables, headers=None):
    req = urllib.request.Request(
        url,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "onegrid", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} from {url}: {e.read(300)!r}") from None
    if body.get("errors"):
        raise RuntimeError(f"GraphQL errors from {url}: {body['errors']}")
    return body["data"]


def window(today):
    """53 Sunday-started weeks, the last one containing today."""
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    return sunday - timedelta(weeks=52), today


GITHUB_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""


def github_range(start, end):
    data = post(
        "https://api.github.com/graphql",
        GITHUB_QUERY,
        {"login": GITHUB_USER, "from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z"},
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    if data["user"] is None:
        raise RuntimeError("GitHub user not found")
    col = data["user"]["contributionsCollection"]
    cal = col["contributionCalendar"]
    days = {d["date"]: d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]}
    print(f"  {start}..{end}: total={cal['totalContributions']} "
          f"restricted={col['restrictedContributionsCount']} days_returned={len(days)}")
    return days


def github(start, end):
    try:
        github_range(start, end)
        print("  full window accepted in one request")
    except RuntimeError as e:
        print(f"  full window rejected: {e}")
    mid = start + timedelta(days=182)
    days = {**github_range(start, mid), **github_range(mid + timedelta(days=1), end)}
    return {d: n for d, n in days.items() if n}


LEETCODE_QUERY = """
query($username: String!, $year: Int) {
  matchedUser(username: $username) {
    userCalendar(year: $year) { activeYears streak totalActiveDays submissionCalendar }
  }
}"""


def leetcode(start, end):
    out = {}
    for year in range(start.year, end.year + 1):
        data = post("https://leetcode.com/graphql", LEETCODE_QUERY,
                    {"username": LEETCODE_USER, "year": year})
        if data["matchedUser"] is None:
            raise RuntimeError("LeetCode user not found")
        cal = data["matchedUser"]["userCalendar"]
        raw = cal["submissionCalendar"]
        stamps = json.loads(raw)
        print(f"  {year}: type={type(raw).__name__} entries={len(stamps)} "
              f"totalActiveDays={cal['totalActiveDays']} activeYears={cal['activeYears']} "
              f"all_utc_midnight={all(int(t) % 86400 == 0 for t in stamps)}")
        print(f"  raw sample: {raw[:120]}")
        for t, n in stamps.items():
            out[datetime.fromtimestamp(int(t), UTC).date().isoformat()] = n
    return {d: n for d, n in out.items() if n and str(start) <= d <= str(end)}


def main():
    start, end = window(datetime.now(UTC).date())
    print(f"window {start}..{end} ({(end - start).days + 1} days)")
    failed = False
    for name in sys.argv[1:] or ["github", "leetcode"]:
        print(f"\n== {name}")
        try:
            days = {"github": github, "leetcode": leetcode}[name](start, end)
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {e}")
            failed = True
            continue
        print(f"  active_days={len(days)} total={sum(days.values())}")
        months = Counter()
        for d, n in days.items():
            months[d[:7]] += n
        print("  by month:", dict(sorted(months.items())))
        print("  last 15 active days:", dict(sorted(days.items())[-15:]))
        print("  DAILY", json.dumps(dict(sorted(days.items()))))
    sys.exit(failed)


if __name__ == "__main__":
    main()
