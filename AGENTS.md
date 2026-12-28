# Logitech G560 Linux GUI

Linux desktop app (PyQt6) to control the RGB lighting of a single Logitech G560 speaker over USB.

## Technology

- Python >= 3.15 (uv currently selects CPython 3.15.0rc2 via `.python-version`; `uv python install 3.15` if missing)
- uv (dependencies and `uv tool` installation)
- Qt 6 / PyQt6
- pyusb (libusb backend)
- Ruff (lint + format), pre-commit, Conventional Commits

## Commands

```bash
uv sync                     # create .venv and install deps (including dev group)
uv run g560-gui             # run from checkout
./scripts/install.sh        # uv tool install + udev rule + desktop entry/icon
./scripts/uninstall.sh      # remove tool, desktop integration, udev rule (keeps config)
uv run ruff check src
uv run ruff format --check src
uv run pre-commit run --all-files
```

- Re-run `./scripts/install.sh` after code/UI changes so the installed `~/.local/bin/g560-gui`
  (`uv tool` copy) matches the checkout. Once the udev rule matches, install.sh skips sudo.
- `pre-commit install` is already done for this clone. Commit messages MUST follow Conventional
  Commits (`--strict`, enforced by the commit-msg hook); hooks run Ruff on pre-commit.
- Never push without asking. Remote is SSH: `git@github.com:MatthewWid/Logitech-G560-Linux-GUI.git`,
  branch `master`.

## Layout

- `src/g560_gui/device.py` — G560 USB protocol, `G560.apply({Light: RGB})`, zone enum, retries.
- `src/g560_gui/config.py` — `Config` dataclass and atomic JSON `ConfigStore` at
  `${XDG_CONFIG_HOME:-~/.config}/g560-gui/config.json`.
- `src/g560_gui/autostart.py` — writes/removes the XDG autostart entry
  `${XDG_CONFIG_HOME:-~/.config}/autostart/g560-gui.desktop`.
- `src/g560_gui/ui.py` — single-screen `MainWindow` with custom-painted widgets, tray, timers,
  color dialogs and reset logic.
- `src/g560_gui/app.py`, `__main__.py` — QApplication entry point, dark Nord palette.
- `src/g560_gui/assets/` — `icon.ico` (from `Logitech-G560-Always-On`), `icon.png`, `check.svg`.
- `packaging/70-logitech-g560.rules` — udev rule installed to
  `/etc/udev/rules.d/70-logitech-g560.rules`; grants `uaccess` to the G560 USB and hidraw nodes.
- `scripts/install.sh`, `scripts/uninstall.sh` — installer/uninstaller.
- `docs/screenshot.png` — README screenshot; regenerate after any visible UI change.

## Hardware / protocol facts

- Device: vendor `0x046d`, product `0x0a78`, HID interface `2` (claimed by `hid-generic` when idle).
- Report: 20 bytes `11 ff 04 3a <zone> 01 RR GG BB` + zero padding; sent via
  `ctrl_transfer(0x21, 0x09, 0x0211, 2, packet)`.
- Zone mapping (confirmed on hardware): `0x00` front left, `0x01` front right,
  `0x02` back left, `0x03` back right.
- **One report per claim cycle**: detach kernel driver, claim interface 2, send one
  `ctrl_transfer`, release, reattach kernel driver. A second transfer inside the same claim fails
  with `EIO`; transient EIO on the first command after USB reprobe is handled by retrying the whole
  cycle (3 attempts, 0.1 s).
- Reference implementation only: `$HOME/dev/g560-led/g560-led.py` (lighting commands only);
  always-on now works by re-sending colors every 15 s, NOT audio tones. Ignore
  `Logitech-G560-Always-On` tone approach (only its `icon.ico` is reused).
- The G560 USB node is root-only without the udev rule. Rule is currently installed and ACLs the
  node to the active desktop user (`getfacl /dev/bus/usb/...`); runtime use must NOT require sudo.
  If the rule is missing, install via `pkexec` (KDE polkit agent is available) or `sudo` in
  install.sh.

## App behavior / conventions

- Default config: all four lights `#00eff7`, master `#00eff7`, rainbow palette (7 colors),
  `lights_on=True`, `brightness=100`, `keep_always_on=True`, `open_on_startup=True`,
  `minimize_to_tray=True`, `front_sync=False`, `back_sync=False`.
- Brightness slider (0-100 in 10% increments, above palette) scales RGB channels on send via
  `config.scale_rgb()`; it never mutates stored colors/master/palette and persists independently.
  Slider changes are debounced 80 ms before re-sending (skipped while lights are off).
- Always-on timer re-sends current colors (scaled by brightness, or black when off) every 15 000 ms.
- When `open_on_startup` is true, `_load_state()` also writes the autostart entry.
- Sync switches: `Front sync`/`Back sync` copy left → right on enable; while on, picking either
  light in the pair sets both. State is enforced/normalized on startup.
- Palette: only `All` color-picker picks and palette-square clicks reorder/add (clicking an existing
  palette color moves it to the front); individual-light picks never touch the palette. Max 12.
  Clicking a palette color while lights are off turns them back on.
- UI theme: background `#2e3440`, accent `#5e81ac`, text `#eceff4`; custom-painted
  `LightCircleWidget` (draws its own labels), `MasterSwatchWidget` (72×64, white outline),
  `ToggleSwitch` (default 44×22; sync switches 36×18), `PaletteSwatch`, `PaletteBar`.
- Checkboxes are followed by a `Reset settings` button that asks for Yes/No confirmation first,
  then restores the full default `Config`, resets controls/timer/autostart, saves and re-applies.
- Window is fixed 580×572; keep it in sync if adding controls.
- Tray uses `icon.ico`, menu Show/Quit, close hides to tray only when enabled and tray available.

## Verification

- Static: `uv run ruff check src`, `uv run ruff format --check src`,
  `uv run pre-commit run --all-files`.
- Hardware: real G560 is connected. Test with `QT_QPA_PLATFORM=offscreen` and a temp
  `XDG_CONFIG_HOME` (avoids touching real config/autostart), instantiate `MainWindow` with `G560()`,
  assert status `Connected to Logitech G560` and config JSON. For color changes, ask the user to
  confirm the physical lights; leave hardware on `#00eff7` afterwards.
- Screenshot: run a temp-XDG script with `MainWindow`, `G560()`, `win.show()`, `app.processEvents()`,
  `win.grab().save("docs/screenshot.png")` on the real Wayland platform (produces 580×512), then
  reset hardware to `#00eff7`. Do not commit demo/fake screenshots if real harness available.
- Commit each logical change separately with Conventional Commits.

## License

MIT (see `LICENSE`, copyright Matthew Widdicombe).
