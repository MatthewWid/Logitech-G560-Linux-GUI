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
        QPalette.ColorRole.Window: "#121212",
        QPalette.ColorRole.WindowText: "#e6e6e6",
        QPalette.ColorRole.Base: "#1e1e1e",
        QPalette.ColorRole.AlternateBase: "#242424",
        QPalette.ColorRole.Text: "#e6e6e6",
        QPalette.ColorRole.Button: "#2a2a2a",
        QPalette.ColorRole.ButtonText: "#e6e6e6",
        QPalette.ColorRole.Highlight: "#3b82f6",
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.ToolTipBase: "#2a2a2a",
        QPalette.ColorRole.ToolTipText: "#e6e6e6",
        QPalette.ColorRole.PlaceholderText: "#8a8a8a",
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
