"""Single-screen control window for the Logitech G560."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QIcon, QMouseEvent, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QColorDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from g560_gui import autostart
from g560_gui.config import MAX_PALETTE, Config, ConfigStore, hex_to_rgb
from g560_gui.device import G560, DeviceError, Light

BACKGROUND = "#121212"
TEXT_COLOR = "#e6e6e6"
MUTED_COLOR = "#8a8a8a"
ACCENT = "#3b82f6"
TRACK_OFF = "#3a3a3a"
OFF_COLOR = "#000000"
ALWAYS_ON_INTERVAL_MS = 15_000
CHECK_ICON = (autostart.asset_path("check.svg")).as_posix()

STYLE_SHEET = f"""
#central {{
    background-color: {BACKGROUND};
}}
QCheckBox {{
    color: {TEXT_COLOR};
    spacing: 8px;
    font-size: 13px;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid #7a7a7a;
    border-radius: 3px;
    background-color: #1e1e1e;
}}
QCheckBox::indicator:hover {{
    border-color: #b0b0b0;
}}
QCheckBox::indicator:checked {{
    border-color: {ACCENT};
    background-color: {ACCENT};
    image: url({CHECK_ICON});
}}
QLabel#status {{
    color: {MUTED_COLOR};
    font-size: 11px;
}}
"""


class LightCircleWidget(QWidget):
    """Large circle for a back light with an overlapping small front-light circle."""

    back_clicked = pyqtSignal()
    front_clicked = pyqtSignal()

    def __init__(self, side: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._side = side
        self._back_color = QColor("#000000")
        self._front_color = QColor("#000000")
        self._big_rect = QRectF(20, 10, 160, 160)
        if side == "left":
            self._small_rect = QRectF(126, 116, 52, 52)
        else:
            self._small_rect = QRectF(22, 116, 52, 52)
        self.setFixedSize(200, 200)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click a circle to choose that light's color")

    def sizeHint(self) -> QSize:
        return QSize(200, 200)

    def set_colors(self, back: str, front: str) -> None:
        self._back_color = QColor(back)
        self._front_color = QColor(front)
        self.update()

    @staticmethod
    def _in_ellipse(rect: QRectF, pos: QPointF) -> bool:
        path = QPainterPath()
        path.addEllipse(rect)
        return path.contains(pos)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            if self._in_ellipse(self._small_rect, pos):
                self.front_clicked.emit()
            elif self._in_ellipse(self._big_rect, pos):
                self.back_clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#ffffff"), 1.5))
        painter.setBrush(self._back_color)
        painter.drawEllipse(self._big_rect)
        painter.setBrush(self._front_color)
        painter.drawEllipse(self._small_rect)
        painter.end()


class MasterSwatchWidget(QWidget):
    """Rectangle between the two circles that sets all four lights."""

    clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor("#000000")
        self.setFixedSize(64, 108)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to set all four lights to one color")

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(255, 255, 255, 110), 1.0))
        painter.setBrush(self._color)
        painter.drawRoundedRect(QRectF(1, 1, 62, 106), 7, 7)
        painter.end()


class ToggleSwitch(QAbstractButton):
    """Pill-shaped on/off switch."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(54, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Turn all lights on or off")

    def paintEvent(self, event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(0, 0, 54, 28)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(ACCENT) if self.isChecked() else QColor(TRACK_OFF))
        painter.drawRoundedRect(track, 14, 14)
        knob_x = 28.0 if self.isChecked() else 2.0
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(knob_x, 2, 24, 24))
        painter.end()


class PaletteSwatch(QAbstractButton):
    clicked_color = pyqtSignal(str)

    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color
        self.setFixedSize(30, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(color)
        self.clicked.connect(lambda: self.clicked_color.emit(self._color))

    def paintEvent(self, event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(255, 255, 255, 130), 1.0))
        painter.setBrush(QColor(self._color))
        painter.drawRoundedRect(QRectF(1, 1, 28, 28), 5, 5)
        painter.end()


class PaletteBar(QWidget):
    color_selected = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_colors(self, colors: list[str]) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for color in colors:
            swatch = PaletteSwatch(color)
            swatch.clicked_color.connect(self.color_selected.emit)
            self._layout.addWidget(swatch)


class MainWindow(QMainWindow):
    def __init__(
        self,
        config: Config,
        store: ConfigStore,
        device: G560,
        icon: QIcon,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._store = store
        self._device = device
        self._icon = icon
        self._quitting = False

        self.setWindowTitle("Logitech G560 Lights")
        self.setWindowIcon(icon)

        self._always_on_timer = QTimer(self)
        self._always_on_timer.setInterval(ALWAYS_ON_INTERVAL_MS)
        self._always_on_timer.timeout.connect(self._reapply_colors)

        self._build_ui()
        self._build_tray()
        self._load_state()

    # ---- UI construction -------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("central")
        central.setStyleSheet(STYLE_SHEET)

        root = QVBoxLayout(central)
        root.setContentsMargins(28, 24, 28, 18)
        root.setSpacing(18)

        circles_row = QHBoxLayout()
        circles_row.setContentsMargins(0, 0, 0, 0)
        circles_row.setSpacing(0)
        circles_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._left_circles = LightCircleWidget("left")
        self._left_circles.back_clicked.connect(lambda: self._pick_light(Light.BACK_LEFT))
        self._left_circles.front_clicked.connect(lambda: self._pick_light(Light.FRONT_LEFT))

        self._right_circles = LightCircleWidget("right")
        self._right_circles.back_clicked.connect(lambda: self._pick_light(Light.BACK_RIGHT))
        self._right_circles.front_clicked.connect(lambda: self._pick_light(Light.FRONT_RIGHT))

        middle = QVBoxLayout()
        middle.setContentsMargins(0, 0, 0, 0)
        middle.setSpacing(12)
        middle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._master_swatch = MasterSwatchWidget()
        self._master_swatch.clicked.connect(self._pick_master_color)
        self._toggle = ToggleSwitch()
        self._toggle.toggled.connect(self._on_toggle_lights)
        middle.addWidget(self._master_swatch, alignment=Qt.AlignmentFlag.AlignCenter)
        middle.addWidget(self._toggle, alignment=Qt.AlignmentFlag.AlignCenter)
        middle_widget = QWidget()
        middle_widget.setLayout(middle)

        circles_row.addWidget(self._left_circles)
        circles_row.addWidget(middle_widget)
        circles_row.addWidget(self._right_circles)
        root.addLayout(circles_row)

        self._palette_bar = PaletteBar()
        self._palette_bar.color_selected.connect(self._apply_master_color)
        root.addWidget(self._palette_bar)

        checkboxes = QVBoxLayout()
        checkboxes.setContentsMargins(0, 0, 0, 0)
        checkboxes.setSpacing(8)
        checkboxes.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._always_on_check = QCheckBox("Keep always-on")
        self._always_on_check.setToolTip(
            "Re-send the light colors every 15 seconds so the lights stay on"
        )
        self._always_on_check.toggled.connect(self._on_always_on_toggled)

        self._startup_check = QCheckBox("Open on startup")
        self._startup_check.setToolTip(
            "Launch the app automatically at login and apply the saved lights immediately"
        )
        self._startup_check.toggled.connect(self._on_startup_toggled)

        self._tray_check = QCheckBox("Minimize to tray on close")
        self._tray_check.setToolTip("Closing the window keeps the app running in the system tray")
        self._tray_check.toggled.connect(self._on_tray_check_toggled)

        for check in (self._always_on_check, self._startup_check, self._tray_check):
            checkboxes.addWidget(check, alignment=Qt.AlignmentFlag.AlignLeft)
        root.addLayout(checkboxes)

        self._status = QLabel()
        self._status.setObjectName("status")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setWordWrap(True)
        self._status.setMinimumHeight(16)
        root.addWidget(self._status)

        self.setCentralWidget(central)
        self.setFixedSize(580, 454)

    def _build_tray(self) -> None:
        self._tray = QSystemTrayIcon(self._icon, self)
        self._tray.setToolTip("Logitech G560 Lights")
        menu = QMenu(self)
        show_action = QAction("Show", self)
        show_action.triggered.connect(self._show_window)
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self._quit)
        menu.addAction(show_action)
        menu.addAction(quit_action)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    # ---- State -----------------------------------------------------------

    def _load_state(self) -> None:
        config = self._config

        self._toggle.blockSignals(True)
        self._toggle.setChecked(config.lights_on)
        self._toggle.blockSignals(False)

        self._always_on_check.blockSignals(True)
        self._always_on_check.setChecked(config.keep_always_on)
        self._always_on_check.blockSignals(False)

        self._startup_check.blockSignals(True)
        self._startup_check.setChecked(config.open_on_startup)
        self._startup_check.blockSignals(False)

        self._tray_check.blockSignals(True)
        self._tray_check.setChecked(config.minimize_to_tray)
        self._tray_check.blockSignals(False)

        if config.keep_always_on:
            self._always_on_timer.start()

        self._refresh_widgets()
        # Apply the saved lighting state as soon as the program opens.
        self._reapply_colors()

    def _refresh_widgets(self) -> None:
        config = self._config
        visible = config.lights_on
        self._left_circles.set_colors(
            config.lights[Light.BACK_LEFT] if visible else OFF_COLOR,
            config.lights[Light.FRONT_LEFT] if visible else OFF_COLOR,
        )
        self._right_circles.set_colors(
            config.lights[Light.BACK_RIGHT] if visible else OFF_COLOR,
            config.lights[Light.FRONT_RIGHT] if visible else OFF_COLOR,
        )
        self._master_swatch.set_color(config.master_color if visible else OFF_COLOR)
        self._palette_bar.set_colors(config.palette)

    def _save(self) -> None:
        try:
            self._store.save(self._config)
        except OSError as exc:
            self._set_status(f"Could not save settings: {exc}", error=True)

    def _set_status(self, message: str, error: bool = False) -> None:
        color = "#f87171" if error else MUTED_COLOR
        self._status.setStyleSheet(f"color: {color}; font-size: 11px;")
        self._status.setText(message)
        self._status.setToolTip(message)

    # ---- Device communication -------------------------------------------

    def _send(self, colors: dict[Light, str]) -> bool:
        try:
            self._device.apply({light: hex_to_rgb(color) for light, color in colors.items()})
        except DeviceError as exc:
            self._set_status(str(exc), error=True)
            return False
        self._set_status("Connected to Logitech G560")
        return True

    def _send_all(self) -> bool:
        return self._send(dict(self._config.lights))

    def _reapply_colors(self) -> None:
        if self._config.lights_on:
            self._send_all()
        else:
            self._send({light: OFF_COLOR for light in Light})

    # ---- User interactions ----------------------------------------------

    def _pick_color(self, initial: str, title: str) -> str | None:
        color = QColorDialog.getColor(QColor(initial), self, title)
        if not color.isValid():
            return None
        return color.name()

    def _remember_color(self, color: str) -> None:
        palette = [item for item in self._config.palette if item != color]
        palette.insert(0, color)
        self._config.palette = palette[:MAX_PALETTE]

    def _pick_light(self, light: Light) -> None:
        names = {
            Light.BACK_LEFT: "Back Left Light",
            Light.FRONT_LEFT: "Front Left Light",
            Light.BACK_RIGHT: "Back Right Light",
            Light.FRONT_RIGHT: "Front Right Light",
        }
        color = self._pick_color(self._config.lights[light], names[light])
        if color is None:
            return

        was_off = not self._config.lights_on
        self._config.lights[light] = color
        if all(self._config.lights[item] == color for item in Light):
            self._config.master_color = color
        self._remember_color(color)
        if was_off:
            self._set_lights_on(True)
        self._refresh_widgets()
        self._save()
        if was_off:
            self._send_all()
        else:
            self._send({light: color})

    def _pick_master_color(self) -> None:
        color = self._pick_color(self._config.master_color, "All Lights Color")
        if color is not None:
            self._apply_master_color(color)

    def _apply_master_color(self, color: str) -> None:
        for light in Light:
            self._config.lights[light] = color
        self._config.master_color = color
        self._remember_color(color)
        if not self._config.lights_on:
            self._set_lights_on(True)
        self._refresh_widgets()
        self._save()
        self._send_all()

    def _set_lights_on(self, on: bool) -> None:
        self._config.lights_on = on
        self._toggle.blockSignals(True)
        self._toggle.setChecked(on)
        self._toggle.blockSignals(False)

    def _on_toggle_lights(self, checked: bool) -> None:
        self._config.lights_on = checked
        self._refresh_widgets()
        self._save()
        if checked:
            self._send_all()
        else:
            self._send({light: OFF_COLOR for light in Light})

    def _on_always_on_toggled(self, checked: bool) -> None:
        self._config.keep_always_on = checked
        if checked:
            self._always_on_timer.start()
            self._reapply_colors()
        else:
            self._always_on_timer.stop()
        self._save()

    def _on_startup_toggled(self, checked: bool) -> None:
        try:
            autostart.set_enabled(checked)
        except OSError as exc:
            self._startup_check.blockSignals(True)
            self._startup_check.setChecked(not checked)
            self._startup_check.blockSignals(False)
            self._set_status(f"Could not update startup entry: {exc}", error=True)
            return
        self._config.open_on_startup = checked
        self._save()

    def _on_tray_check_toggled(self, checked: bool) -> None:
        self._config.minimize_to_tray = checked
        self._save()

    # ---- Tray and window lifecycle --------------------------------------

    def _show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible():
                self.hide()
            else:
                self._show_window()

    def _quit(self) -> None:
        self._quitting = True
        self._always_on_timer.stop()
        self._tray.hide()
        QApplication.quit()

    def closeEvent(self, event: object) -> None:
        if (
            not self._quitting
            and self._config.minimize_to_tray
            and QSystemTrayIcon.isSystemTrayAvailable()
        ):
            self.hide()
            event.ignore()
            return
        self._quitting = True
        self._always_on_timer.stop()
        self._tray.hide()
        event.accept()
        QApplication.quit()
