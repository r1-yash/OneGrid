"""Keep each source's last good data as JSON."""
import json
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Snapshot:
    fetched_on: date
    days: dict[date, int]


def _path(folder, name):
    return folder / "data" / f"{name}.json"


def save(folder, name, username, snapshot):
    path = _path(folder, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = {
        "username": username,
        "fetched_on": snapshot.fetched_on.isoformat(),
        "days": {d.isoformat(): n for d, n in sorted(snapshot.days.items())},
    }
    path.write_text(json.dumps(content, indent=1) + "\n")


def load(folder, name, username):
    """Return the saved snapshot, or None if there is none for this username."""
    path = _path(folder, name)
    if not path.exists():
        return None
    raw = json.loads(path.read_text())
    if raw["username"] != username:
        return None
    days = {date.fromisoformat(d): n for d, n in raw["days"].items()}
    return Snapshot(date.fromisoformat(raw["fetched_on"]), days)
