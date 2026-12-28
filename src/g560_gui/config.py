"""Persistent settings for the G560 GUI."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from g560_gui.device import Light

DEFAULT_COLOR = "#00eff7"
DEFAULT_PALETTE = [
    "#ff0000",
    "#ff7f00",
    "#ffff00",
    "#00ff00",
    "#0000ff",
    "#4b0082",
    "#8b00ff",
]
MAX_PALETTE = 12
LIGHT_NAMES = {light.name.lower(): light for light in Light}
_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


def normalize_color(value: object) -> str | None:
    """Return a lowercase #rrggbb string for valid input, otherwise None."""
    if not isinstance(value, str):
        return None
    match = _HEX_RE.match(value.strip())
    if match is None:
        return None
    return f"#{match.group(1).lower()}"


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    color = normalize_color(value)
    if color is None:
        raise ValueError(f"Invalid color: {value!r}")
    return (int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16))


def scale_rgb(color: tuple[int, int, int], brightness: int) -> tuple[int, int, int]:
    """Scale an RGB color by a 0-100 brightness percentage."""
    factor = max(0, min(100, brightness)) / 100
    return (
        round(color[0] * factor),
        round(color[1] * factor),
        round(color[2] * factor),
    )


@dataclass
class Config:
    lights: dict[Light, str] = field(
        default_factory=lambda: {light: DEFAULT_COLOR for light in Light}
    )
    master_color: str = DEFAULT_COLOR
    lights_on: bool = True
    brightness: int = 100
    palette: list[str] = field(default_factory=lambda: list(DEFAULT_PALETTE))
    keep_always_on: bool = True
    open_on_startup: bool = True
    minimize_to_tray: bool = True
    front_sync: bool = False
    back_sync: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "lights": {light.name.lower(): self.lights[light] for light in Light},
            "master_color": self.master_color,
            "lights_on": self.lights_on,
            "brightness": self.brightness,
            "palette": self.palette,
            "keep_always_on": self.keep_always_on,
            "open_on_startup": self.open_on_startup,
            "minimize_to_tray": self.minimize_to_tray,
            "front_sync": self.front_sync,
            "back_sync": self.back_sync,
        }

    @classmethod
    def from_dict(cls, raw: object) -> Config:
        config = cls()
        if not isinstance(raw, dict):
            return config

        raw_lights = raw.get("lights")
        if isinstance(raw_lights, dict):
            for name, value in raw_lights.items():
                light = LIGHT_NAMES.get(name)
                color = normalize_color(value)
                if light is not None and color is not None:
                    config.lights[light] = color

        master = normalize_color(raw.get("master_color"))
        if master is not None:
            config.master_color = master

        brightness = raw.get("brightness")
        if isinstance(brightness, int) and not isinstance(brightness, bool):
            clamped = max(0, min(100, brightness))
            config.brightness = min(100, ((clamped + 5) // 10) * 10)

        for key in (
            "lights_on",
            "keep_always_on",
            "open_on_startup",
            "minimize_to_tray",
            "front_sync",
            "back_sync",
        ):
            value = raw.get(key)
            if isinstance(value, bool):
                setattr(config, key, value)

        raw_palette = raw.get("palette")
        if isinstance(raw_palette, list):
            palette: list[str] = []
            for item in raw_palette:
                color = normalize_color(item)
                if color is not None and color not in palette:
                    palette.append(color)
                if len(palette) >= MAX_PALETTE:
                    break
            if palette:
                config.palette = palette

        return config


def default_config_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "g560-gui" / "config.json"


class ConfigStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_config_path()

    def load(self) -> Config:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except OSError, json.JSONDecodeError:
            return Config()
        return Config.from_dict(raw)

    def save(self, config: Config) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(config.to_dict(), indent=2) + "\n"
        fd, temp_name = tempfile.mkstemp(
            dir=self.path.parent, prefix=f".{self.path.name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(temp_name, self.path)
        except OSError:
            Path(temp_name).unlink(missing_ok=True)
            raise
