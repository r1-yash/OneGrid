"""A small GraphQL client that treats every kind of failure as an exception."""
import json
import time
import urllib.error
import urllib.request

ATTEMPTS = 3


class SourceError(Exception):
    """A source could not be read. Messages must never contain credentials."""


def post(url, query, variables, headers=None):
    request = urllib.request.Request(
        url,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "onegrid", **(headers or {})},
    )
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.load(response)
            break
        except urllib.error.HTTPError as e:
            # A 4xx is a definite answer (bad token, blocked, rate limited), so don't push.
            if e.code < 500 or attempt == ATTEMPTS:
                raise SourceError(f"HTTP {e.code} from {url}") from None
        except json.JSONDecodeError:
            raise SourceError(f"{url} did not return JSON") from None
        except OSError as e:
            if attempt == ATTEMPTS:
                raise SourceError(f"could not reach {url}: {e}") from None
        time.sleep(5 * attempt)

    # GraphQL reports errors inside an HTTP 200 response.
    if body.get("errors"):
        raise SourceError(f"{url} returned errors: {[e.get('message') for e in body['errors']]}")
    if not body.get("data"):
        raise SourceError(f"{url} returned no data")
    return body["data"]
