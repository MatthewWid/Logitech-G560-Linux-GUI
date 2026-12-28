"""Single-screen control window for the Logitech G560."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PyQt6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QColorDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from g560_gui import autostart
from g560_gui.config import MAX_PALETTE, Config, ConfigStore, hex_to_rgb, scale_rgb
from g560_gui.device import G560, DeviceError, Light

BACKGROUND = "#2e3440"
TEXT_COLOR = "#eceff4"
MUTED_COLOR = "#a3abb8"
ACCENT = "#5e81ac"
TRACK_OFF = "#4c566a"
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
    border: 1px solid #81a1c1;
    border-radius: 3px;
    background-color: #3b4252;
}}
QCheckBox::indicator:hover {{
    border-color: {TEXT_COLOR};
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
QLabel#controlLabel {{
    color: {TEXT_COLOR};
    font-size: 13px;
}}
QLabel#smallLabel {{
    color: {MUTED_COLOR};
    font-size: 10px;
}}
QLabel#valueLabel {{
    color: {TEXT_COLOR};
    font-size: 12px;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background-color: #4c566a;
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background-color: {ACCENT};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background-color: {TEXT_COLOR};
    width: 14px;
    margin: -5px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    background-color: #ffffff;
}}
QPushButton#resetButton {{
    color: {TEXT_COLOR};
    background-color: #3b4252;
    border: 1px solid #4c566a;
    border-radius: 5px;
    padding: 4px 12px;
    font-size: 12px;
}}
QPushButton#resetButton:hover {{
    background-color: #434c5e;
    border-color: #81a1c1;
}}
QPushButton#resetButton:pressed {{
    background-color: {BACKGROUND};
}}
"""


class LightCircleWidget(QWidget):
    """Large circle for a back light with an overlapping small front-light circle."""

    back_clicked = pyqtSignal()
    front_clicked = pyqtSignal()

    def __init__(self, side: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._side = side
        self._back_label = "Back Left" if side == "left" else "Back Right"
        self._front_label = "Front Left" if side == "left" else "Front Right"
        self._back_color = QColor("#000000")
        self._front_color = QColor("#000000")
        self._big_rect = QRectF(20, 10, 160, 160)
        if side == "left":
            self._small_rect = QRectF(126, 116, 52, 52)
        else:
            self._small_rect = QRectF(22, 116, 52, 52)
        self.setFixedSize(200, 224)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click a circle to choose that light's color")

    def sizeHint(self) -> QSize:
        return QSize(200, 224)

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

        align = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
        base_font = painter.font()
        back_font = QFont(base_font)
        back_font.setPixelSize(13)
        painter.setFont(back_font)
        painter.setPen(QColor(TEXT_COLOR))
        painter.drawText(QRectF(20, 176, 160, 20), align, self._back_label)

        front_font = QFont(base_font)
        front_font.setPixelSize(12)
        painter.setFont(front_font)
        painter.setPen(QColor("#d8dee9"))
        center_x = self._small_rect.center().x()
        painter.drawText(QRectF(center_x - 50, 200, 100, 18), align, self._front_label)
        painter.end()


class MasterSwatchWidget(QWidget):
    """Rectangle between the two circles that sets all four lights."""

    clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor("#000000")
        self.setFixedSize(72, 64)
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
        painter.setPen(QPen(QColor("#ffffff"), 1.5))
        painter.setBrush(self._color)
        painter.drawRoundedRect(QRectF(1, 1, 70, 62), 6, 6)
        painter.end()


class ToggleSwitch(QAbstractButton):
    """Pill-shaped on/off switch."""

    def __init__(self, width: int = 44, height: int = 22, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = float(self.width())
        height = float(self.height())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(ACCENT) if self.isChecked() else QColor(TRACK_OFF))
        painter.drawRoundedRect(QRectF(0, 0, width, height), height / 2, height / 2)
        knob_size = height - 4
        knob_x = width - knob_size - 2 if self.isChecked() else 2.0
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(knob_x, 2, knob_size, knob_size))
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

        self._brightness_timer = QTimer(self)
        self._brightness_timer.setSingleShot(True)
        self._brightness_timer.setInterval(80)
        self._brightness_timer.timeout.connect(self._apply_brightness)

        self._build_ui()
        self._build_tray()
        self._load_state()

    # ---- UI construction -------------------------------------------------

    @staticmethod
    def _label(text: str, object_name: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName(object_name)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return label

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
        middle.setSpacing(4)
        middle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._master_swatch = MasterSwatchWidget()
        self._master_swatch.clicked.connect(self._pick_master_color)

        self._toggle = ToggleSwitch(44, 22)
        self._toggle.setToolTip("Turn all lights on or off")
        self._toggle.toggled.connect(self._on_toggle_lights)

        self._back_sync = ToggleSwitch(36, 18)
        self._back_sync.setToolTip("Keep Back Right in sync with Back Left")
        self._back_sync.toggled.connect(lambda checked: self._on_sync_toggled(False, checked))

        self._front_sync = ToggleSwitch(36, 18)
        self._front_sync.setToolTip("Keep Front Right in sync with Front Left")
        self._front_sync.toggled.connect(lambda checked: self._on_sync_toggled(True, checked))

        sync_row = QHBoxLayout()
        sync_row.setContentsMargins(0, 0, 0, 0)
        sync_row.setSpacing(10)
        sync_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        back_sync_column = QVBoxLayout()
        back_sync_column.setContentsMargins(0, 0, 0, 0)
        back_sync_column.setSpacing(3)
        back_sync_column.setAlignment(Qt.AlignmentFlag.AlignCenter)
        back_sync_column.addWidget(self._back_sync, alignment=Qt.AlignmentFlag.AlignCenter)
        back_sync_column.addWidget(self._label("Back sync", "smallLabel"))

        front_sync_column = QVBoxLayout()
        front_sync_column.setContentsMargins(0, 0, 0, 0)
        front_sync_column.setSpacing(3)
        front_sync_column.setAlignment(Qt.AlignmentFlag.AlignCenter)
        front_sync_column.addWidget(self._front_sync, alignment=Qt.AlignmentFlag.AlignCenter)
        front_sync_column.addWidget(self._label("Front sync", "smallLabel"))

        sync_row.addLayout(back_sync_column)
        sync_row.addLayout(front_sync_column)

        middle.addWidget(self._master_swatch, alignment=Qt.AlignmentFlag.AlignCenter)
        middle.addWidget(self._label("All", "controlLabel"))
        middle.addSpacing(8)
        middle.addWidget(self._toggle, alignment=Qt.AlignmentFlag.AlignCenter)
        middle.addWidget(self._label("On/Off", "controlLabel"))
        middle.addSpacing(8)
        middle.addLayout(sync_row)

        middle_widget = QWidget()
        middle_widget.setFixedWidth(116)
        middle_widget.setLayout(middle)

        circles_row.addWidget(self._left_circles)
        circles_row.addWidget(middle_widget)
        circles_row.addWidget(self._right_circles)
        root.addLayout(circles_row)

        brightness_column = QVBoxLayout()
        brightness_column.setContentsMargins(0, 0, 0, 0)
        brightness_column.setSpacing(5)
        brightness_column.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._brightness_slider = QSlider(Qt.Orientation.Horizontal)
        self._brightness_slider.setRange(0, 100)
        self._brightness_slider.setSingleStep(10)
        self._brightness_slider.setPageStep(10)
        self._brightness_slider.setFixedWidth(260)
        self._brightness_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self._brightness_slider.setToolTip(
            "Brightness of all four lights in 10% increments; does not change their colors"
        )
        self._brightness_slider.valueChanged.connect(self._on_brightness_changed)
        brightness_label_row = QHBoxLayout()
        brightness_label_row.setContentsMargins(0, 0, 0, 0)
        brightness_label_row.setSpacing(6)
        brightness_label_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brightness_label = self._label("Brightness", "controlLabel")
        self._brightness_value = QLabel("100%")
        self._brightness_value.setObjectName("valueLabel")
        self._brightness_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brightness_label_row.addWidget(brightness_label)
        brightness_label_row.addWidget(self._brightness_value)
        brightness_column.addWidget(self._brightness_slider, alignment=Qt.AlignmentFlag.AlignCenter)
        brightness_column.addLayout(brightness_label_row)
        root.addLayout(brightness_column)

        self._palette_bar = PaletteBar()
        self._palette_bar.color_selected.connect(self._on_palette_color)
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

        reset_row = QHBoxLayout()
        reset_row.setContentsMargins(0, 0, 0, 0)
        reset_row.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._reset_button = QPushButton("Reset settings")
        self._reset_button.setObjectName("resetButton")
        self._reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reset_button.setToolTip("Restore the default color, recent colors and settings")
        self._reset_button.clicked.connect(self._confirm_reset)
        reset_row.addWidget(self._reset_button)
        root.addLayout(reset_row)

        self._status = QLabel()
        self._status.setObjectName("status")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setWordWrap(True)
        self._status.setMinimumHeight(16)
        root.addWidget(self._status)

        self.setCentralWidget(central)
        self.setFixedSize(580, 572)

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

    def _load_controls(self) -> None:
        config = self._config
        states = (
            (self._toggle, config.lights_on),
            (self._always_on_check, config.keep_always_on),
            (self._startup_check, config.open_on_startup),
            (self._tray_check, config.minimize_to_tray),
            (self._back_sync, config.back_sync),
            (self._front_sync, config.front_sync),
        )
        for button, checked in states:
            button.blockSignals(True)
            button.setChecked(checked)
            button.blockSignals(False)

        brightness = min(100, ((config.brightness + 5) // 10) * 10)
        config.brightness = brightness
        self._brightness_slider.blockSignals(True)
        self._brightness_slider.setValue(brightness)
        self._brightness_slider.blockSignals(False)
        self._brightness_value.setText(f"{brightness}%")

    def _load_state(self) -> None:
        config = self._config
        self._load_controls()

        if config.keep_always_on:
            self._always_on_timer.start()

        sync_changed = False
        if config.back_sync and config.lights[Light.BACK_RIGHT] != config.lights[Light.BACK_LEFT]:
            config.lights[Light.BACK_RIGHT] = config.lights[Light.BACK_LEFT]
            sync_changed = True
        if (
            config.front_sync
            and config.lights[Light.FRONT_RIGHT] != config.lights[Light.FRONT_LEFT]
        ):
            config.lights[Light.FRONT_RIGHT] = config.lights[Light.FRONT_LEFT]
            sync_changed = True
        if sync_changed:
            self._save()

        startup_error: str | None = None
        if config.open_on_startup:
            try:
                autostart.set_enabled(True)
            except OSError as exc:
                startup_error = f"Could not update startup entry: {exc}"

        self._refresh_widgets()
        # Apply the saved lighting state as soon as the program opens.
        self._reapply_colors()
        if startup_error is not None:
            self._set_status(startup_error, error=True)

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
        brightness = self._config.brightness
        try:
            self._device.apply(
                {light: scale_rgb(hex_to_rgb(color), brightness) for light, color in colors.items()}
            )
        except DeviceError as exc:
            self._set_status(str(exc), error=True)
            return False
        self._set_status("Connected to Logitech G560")
        return True

    def _send_all(self) -> bool:
        return self._send(dict(self._config.lights))

    def _reapply_colors(self) -> bool:
        if self._config.lights_on:
            return self._send_all()
        return self._send({light: OFF_COLOR for light in Light})

    def _apply_brightness(self) -> None:
        if self._config.lights_on:
            self._send_all()

    # ---- User interactions ----------------------------------------------

    def _on_brightness_changed(self, value: int) -> None:
        snapped = min(100, ((value + 5) // 10) * 10)
        if snapped != value:
            self._brightness_slider.blockSignals(True)
            self._brightness_slider.setValue(snapped)
            self._brightness_slider.blockSignals(False)
            value = snapped
        self._config.brightness = value
        self._brightness_value.setText(f"{value}%")
        self._save()
        if self._config.lights_on:
            self._brightness_timer.start()

    def _pick_color(self, initial: str, title: str) -> str | None:
        color = QColorDialog.getColor(QColor(initial), self, title)
        if not color.isValid():
            return None
        return color.name()

    def _remember_color(self, color: str) -> None:
        palette = [item for item in self._config.palette if item != color]
        palette.insert(0, color)
        self._config.palette = palette[:MAX_PALETTE]

    def _sync_targets(self, light: Light) -> tuple[Light, ...]:
        if self._config.front_sync and light in (Light.FRONT_LEFT, Light.FRONT_RIGHT):
            return (Light.FRONT_LEFT, Light.FRONT_RIGHT)
        if self._config.back_sync and light in (Light.BACK_LEFT, Light.BACK_RIGHT):
            return (Light.BACK_LEFT, Light.BACK_RIGHT)
        return (light,)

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
        targets = self._sync_targets(light)
        for target in targets:
            self._config.lights[target] = color
        if all(self._config.lights[item] == color for item in Light):
            self._config.master_color = color
        if was_off:
            self._set_lights_on(True)
        self._refresh_widgets()
        self._save()
        if was_off:
            self._send_all()
        else:
            self._send({target: color for target in targets})

    def _pick_master_color(self) -> None:
        color = self._pick_color(self._config.master_color, "All Lights Color")
        if color is not None:
            self._apply_master_color(color)

    def _on_palette_color(self, color: str) -> None:
        self._apply_master_color(color, remember=True)

    def _apply_master_color(self, color: str, remember: bool = True) -> None:
        for light in Light:
            self._config.lights[light] = color
        self._config.master_color = color
        if remember:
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

    def _on_sync_toggled(self, front: bool, checked: bool) -> None:
        if front:
            self._config.front_sync = checked
            left, right = Light.FRONT_LEFT, Light.FRONT_RIGHT
        else:
            self._config.back_sync = checked
            left, right = Light.BACK_LEFT, Light.BACK_RIGHT

        if checked:
            color = self._config.lights[left]
            if self._config.lights[right] != color:
                self._config.lights[right] = color
                self._refresh_widgets()
                if self._config.lights_on:
                    self._send({right: color})
        self._save()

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

    def _confirm_reset(self) -> None:
        reply = QMessageBox.question(
            self,
            "Reset settings",
            "Are you sure? This resets all colors, recent colors, brightness and settings to "
            "their defaults.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._reset_settings()

    def _reset_settings(self) -> None:
        defaults = Config()
        self._config.lights = defaults.lights
        self._config.master_color = defaults.master_color
        self._config.lights_on = defaults.lights_on
        self._config.brightness = defaults.brightness
        self._config.palette = defaults.palette
        self._config.keep_always_on = defaults.keep_always_on
        self._config.open_on_startup = defaults.open_on_startup
        self._config.minimize_to_tray = defaults.minimize_to_tray
        self._config.front_sync = defaults.front_sync
        self._config.back_sync = defaults.back_sync
        self._load_controls()

        if self._config.keep_always_on:
            self._always_on_timer.start()
        else:
            self._always_on_timer.stop()

        startup_error: str | None = None
        try:
            autostart.set_enabled(self._config.open_on_startup)
        except OSError as exc:
            startup_error = f"Could not update startup entry: {exc}"

        self._brightness_timer.stop()
        self._refresh_widgets()
        self._save()
        applied = self._reapply_colors()
        if startup_error is not None:
            self._set_status(startup_error, error=True)
        elif applied:
            self._set_status("Settings reset to defaults")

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
        self._brightness_timer.stop()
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
        self._brightness_timer.stop()
        self._tray.hide()
        event.accept()
        QApplication.quit()
