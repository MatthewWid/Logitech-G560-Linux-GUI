# Logitech G560 Linux GUI

A small Linux GUI to control the RGB lighting on a Logitech G560 gaming speaker.

![Logitech G560 Lights window](docs/screenshot.png)

## Features

- Control all four lighting zones with labeled controls: **Back Left**, **Front Left**, **Back Right**, and **Front Right**.
- Click a large circle to change a back light, or its overlapping small circle to change a front light.
- Use the **All** rectangle between the circles to set all four lights to one color.
- Toggle all lights on or off with the **On/Off** switch below the rectangle.
- Use the **Back sync** and **Front sync** switches to keep each right-side light in sync with its left-side counterpart.
- Pick from a row of recent and default rainbow colors; selecting one applies it to all four lights.
- **Keep always-on** (enabled by default): re-sends the current colors every 15 seconds so the lights do not turn off after inactivity.
- **Open on startup** (enabled by default): launches the app at login and applies the saved lighting state immediately.
- **Minimize to tray on close** (enabled by default): closing the window keeps the app running in the system tray. Use the tray menu to show the window again or quit.

The palette, chosen colors, sync switches, and checkbox states are saved to
`${XDG_CONFIG_HOME:-~/.config}/g560-gui/config.json` (JSON) and restored on the next run.

## Requirements

- Linux with a desktop session (tested on Fedora 44 KDE; Debian-based distributions should work the
  same way because the udev rule uses logind `uaccess`)
- [uv](https://docs.astral.sh/uv/) (it installs Python 3.15 and the dependencies automatically)
- A Logitech G560 speaker connected over USB

## Installation

Clone the repository and run the installer:

```bash
git clone https://github.com/MatthewWid/Logitech-G560-Linux-GUI.git
cd Logitech-G560-Linux-GUI
./scripts/install.sh
```

The script:

1. Installs the app into an isolated `uv tool` environment and puts `g560-gui` on your `PATH`
   (`~/.local/bin`).
2. Installs a udev rule to `/etc/udev/rules.d/70-logitech-g560.rules` (this is the only step that
   asks for `sudo`, and only once). The rule grants the logged-in desktop user access to the G560,
   so the application itself never needs root.
3. Adds **Logitech G560 Lights** to your application menu with its icon.

Launch it from the application menu or by running:

```bash
g560-gui
```

> **Why sudo is not required at runtime:** without the udev rule, the G560's USB device node is
> owned by `root:root` and opening it as a normal user fails with a permission error. With the rule
> installed, the device carries a `uaccess` ACL for the active desktop session, so sending lighting
> commands works as a regular user. (This was verified on Fedora 44: access failed before the rule
> and succeeded after it.)

### Uninstall

```bash
./scripts/uninstall.sh
```

This removes the desktop entry, icon, autostart entry, the `uv tool` install, and the udev rule
(using `sudo`). The config file in `~/.config/g560-gui/` is kept.

## Usage

- **Back lights:** click the large left or right circle labeled **Back Left** / **Back Right**.
- **Front lights:** click the small circle at the bottom-right of the left circle or bottom-left of
  the right circle, labeled **Front Left** / **Front Right**.
- **All lights:** click the **All** rectangle between the circles, or click any palette square below.
  Picking a color with the **All** color picker adds it to the front of the palette; picking colors
  for individual lights does not change the palette.
- **Sync switches:** **Back sync** keeps Back Right equal to Back Left, and **Front sync** keeps
  Front Right equal to Front Left. Toggling one on immediately copies the left light's color to the
  right light. While sync is on, changing either light in the pair updates both to the new color.
- **On/off:** use the **On/Off** switch below the rectangle. Your chosen colors are remembered when
  you turn the lights back on.
- **Keep always-on:** the G560 turns its lighting off after a period without audio activity. Enabling
  this re-sends the current color commands every 15 seconds, which keeps the lights on. The timer
  starts immediately when enabled, and the setting persists across runs. If the lights are toggled
  off, the always-on timer keeps them off.
- **Open on startup:** writes or removes
  `${XDG_CONFIG_HOME:-~/.config}/autostart/g560-gui.desktop`. The entry is enabled by default. On
  launch the app immediately applies the saved colors (or the off state).
- **Minimize to tray on close:** when enabled, closing the window hides it; the tray icon menu has
  **Show** and **Quit**. When disabled, closing the window quits the app.

The status line at the bottom shows whether the G560 was reached, or an error such as a missing
speaker or a missing udev rule.

## Development

```bash
uv sync
uv run g560-gui
```

Development mode uses the project `.venv` and the same config file as the installed app. To test the
config in isolation, set `XDG_CONFIG_HOME` to a temporary directory.

Install the Git hooks (Ruff lint/format and Conventional Commits commit-message validation):

```bash
uv run pre-commit install
```

Run the checks manually:

```bash
uv run ruff check src
uv run ruff format --check src
uv run pre-commit run --all-files
```

The project uses Python 3.15 (`uv` downloads it on demand), PyQt6, and pyusb.

## License

MIT
