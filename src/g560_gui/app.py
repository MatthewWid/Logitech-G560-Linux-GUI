"""Application entry point."""

from __future__ import annotations

import sys

from PyQt6.QtGui import QColor, QIcon, QPalette
from PyQt6.QtWidgets import QApplication

from g560_gui.autostart import asset_path
from g560_gui.config import ConfigStore
from g560_gui.device import G560
from g560_gui.ui import MainWindow


def _apply_dark_palette(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    colors = {
        QPalette.ColorRole.Window: "#2e3440",
        QPalette.ColorRole.WindowText: "#eceff4",
        QPalette.ColorRole.Base: "#272c36",
        QPalette.ColorRole.AlternateBase: "#3b4252",
        QPalette.ColorRole.Text: "#eceff4",
        QPalette.ColorRole.Button: "#3b4252",
        QPalette.ColorRole.ButtonText: "#eceff4",
        QPalette.ColorRole.Highlight: "#88c0d0",
        QPalette.ColorRole.HighlightedText: "#2e3440",
        QPalette.ColorRole.ToolTipBase: "#3b4252",
        QPalette.ColorRole.ToolTipText: "#eceff4",
        QPalette.ColorRole.PlaceholderText: "#a3abb8",
    }
    for role, value in colors.items():
        palette.setColor(role, QColor(value))
    app.setPalette(palette)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("g560-gui")
    app.setApplicationDisplayName("Logitech G560 Lights")
    app.setDesktopFileName("g560-gui")
    app.setQuitOnLastWindowClosed(False)
    _apply_dark_palette(app)

    icon = QIcon(str(asset_path("icon.ico")))
    app.setWindowIcon(icon)

    store = ConfigStore()
    window = MainWindow(store.load(), store, G560(), icon)
    window.show()
    return app.exec()
