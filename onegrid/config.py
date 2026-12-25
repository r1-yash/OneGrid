"""Load and check config.toml."""
import tomllib
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Palette:
    light: list[str]
    dark: list[str]


@dataclass(frozen=True)
class Source:
    name: str
    label: str
    unit: str
    username: str
    thresholds: list[int]
    palette: Palette


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    combined: Palette
    sources: list[Source]


def _palette(section, where):
    if len(section["light"]) != 4 or len(section["dark"]) != 4:
        raise ValueError(f"{where}: light and dark each need 4 colours")
    return Palette(section["light"], section["dark"])


def load(path):
    raw = tomllib.loads(Path(path).read_text())
    sources = []
    for name, s in raw["sources"].items():
        if not s.get("enabled", True):
            continue
        t = s["thresholds"]
        if len(t) != 4 or t[0] < 1 or sorted(set(t)) != t:
            raise ValueError(f"{name}: thresholds must be 4 increasing numbers, starting at 1 or more")
        sources.append(Source(name, s["label"], s["unit"], s["username"], t, _palette(s, name)))
    if not sources:
        raise ValueError("no sources are enabled")
    return Config(ZoneInfo(raw.get("timezone", "UTC")), _palette(raw["combined"], "combined"), sources)
