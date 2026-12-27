"""XDG autostart entry management."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

AUTOSTART_FILENAME = "g560-gui.desktop"
RESERVED_EXEC_CHARS = set(" \t\n\"'\\><~|&;$*?#()`")


def _config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def autostart_path() -> Path:
    return _config_home() / "autostart" / AUTOSTART_FILENAME


def asset_path(filename: str) -> Path:
    return Path(__file__).resolve().parent / "assets" / filename


def launch_command() -> list[str]:
    """Best command to relaunch this app from an autostart entry."""
    installed = shutil.which("g560-gui")
    if installed:
        return [installed]
    argv0 = Path(sys.argv[0])
    if argv0.name == "g560-gui" and argv0.exists():
        return [str(argv0.resolve())]
    return [sys.executable, "-m", "g560_gui"]


def _quote_exec_arg(arg: str) -> str:
    if not any(char in RESERVED_EXEC_CHARS for char in arg):
        return arg
    escaped = arg.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return f'"{escaped}"'


def desktop_entry() -> str:
    exec_line = " ".join(_quote_exec_arg(arg) for arg in launch_command())
    icon = asset_path("icon.png")
    return "\n".join(
        [
            "[Desktop Entry]",
            "Type=Application",
            "Name=Logitech G560 Lights",
            "Comment=Control Logitech G560 RGB lighting",
            f"Exec={exec_line}",
            f"Icon={icon}",
            "Terminal=false",
            "X-GNOME-Autostart-enabled=true",
            "",
        ]
    )


def set_enabled(enabled: bool) -> None:
    path = autostart_path()
    if enabled:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(desktop_entry(), encoding="utf-8")
    else:
        path.unlink(missing_ok=True)
