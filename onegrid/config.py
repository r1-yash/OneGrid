"""Load and check config.toml."""
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Palette:
    light: str
    dark: str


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
    sources: list[Source]


def _palette(section, where):
    for mode in ("light", "dark"):
        colour = section[mode]
        if not isinstance(colour, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", colour):
            raise ValueError(f'{where}: {mode} must be one colour such as "#3157e0"')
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
    return Config(ZoneInfo(raw.get("timezone", "UTC")), sources)
