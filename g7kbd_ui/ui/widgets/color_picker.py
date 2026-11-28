# SPDX-License-Identifier: AGPL-3.0-or-later
"""Complete RGB Color Picker widget: interactive HSV surface, Hex input, R/G/B spinboxes, presets, and history."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QMouseEvent, QPainter, QPen
from PyQt6.QtWidgets import (
    QColorDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import NAMED_COLORS
from g7kbd_ui.models.effects import hex_to_rgb_tuple, normalize_hex_color, rgb_tuple_to_hex


class _HueSatCanvas(QWidget):
    """Interactive 2D Hue (X) × Saturation (Y) color picker surface."""

    hs_changed = pyqtSignal(int, int)  # hue (0..359), sat (0..255)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(210, 128)
        self.setMaximumHeight(150)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._hue = 195
        self._sat = 255
        self._val = 255
        self._cached_img: QImage | None = None
        self._cached_val: int = -1

    def set_hsv(self, h: int, s: int, v: int) -> None:
        self._hue = max(0, min(359, h))
        self._sat = max(0, min(255, s))
        if v != self._val:
            self._val = max(0, min(255, v))
            self._cached_img = None
        self.update()

    def resizeEvent(self, event) -> None:
        self._cached_img = None
        super().resizeEvent(event)

    def _ensure_image(self) -> QImage:
        w = max(2, self.width())
        h = max(2, self.height())
        if self._cached_img is not None and self._cached_img.size() == self.size() and self._cached_val == self._val:
            return self._cached_img

        img = QImage(w, h, QImage.Format.Format_RGB32)
        for y in range(h):
            sat = int(255 * (1.0 - y / float(h - 1)))
            for x in range(w):
                hue = int(359 * (x / float(w - 1)))
                img.setPixel(x, y, QColor.fromHsv(hue, sat, self._val).rgb())
        self._cached_img = img
        self._cached_val = self._val
        return img

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        img = self._ensure_image()
        painter.drawImage(0, 0, img)

        # Border
        painter.setPen(QPen(QColor("#2E384D"), 1.2))
        painter.drawRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))

        # Crosshair reticle
        cx = (self._hue / 359.0) * (self.width() - 1)
        cy = (1.0 - self._sat / 255.0) * (self.height() - 1)
        painter.setPen(QPen(QColor("#000000"), 2.6))
        painter.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
        painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
        painter.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
        painter.end()

    def _pick_at(self, pos: QPointF) -> None:
        w = max(1.0, float(self.width() - 1))
        h = max(1.0, float(self.height() - 1))
        x = max(0.0, min(w, pos.x()))
        y = max(0.0, min(h, pos.y()))
        self._hue = int(round((x / w) * 359))
        self._sat = int(round((1.0 - y / h) * 255))
        self.update()
        self.hs_changed.emit(self._hue, self._sat)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pick_at(event.position())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._pick_at(event.position())


class ColorPickerWidget(QFrame):
    """Full-featured color selector with visual picker, Hex, RGB spinboxes, presets, and recent colors."""

    color_changed = pyqtSignal(str)  # Emits uppercase 6-char hex RRGGBB
    color_committed = pyqtSignal(str)  # Emits when user selects a swatch or finishes editing

    def __init__(
        self,
        title: str | None = None,
        initial_hex: str = "00BFFF",
        recent_colors: list[str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SubCard")
        self._hex = normalize_hex_color(initial_hex)
        self._updating = False

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # Header row: Title + Current swatch + Hex field + Dialog button
        header = QHBoxLayout()
        self.lbl_title = QLabel(title if title is not None else tr("Color"))
        self.lbl_title.setObjectName("CardTitle")
        header.addWidget(self.lbl_title)
        header.addStretch()

        self.swatch_preview = QFrame()
        self.swatch_preview.setFixedSize(28, 28)
        header.addWidget(self.swatch_preview)

        lbl_hash = QLabel("#")
        lbl_hash.setObjectName("MutedLabel")
        header.addWidget(lbl_hash)

        self.edit_hex = QLineEdit(self._hex)
        self.edit_hex.setMaxLength(7)
        self.edit_hex.setFixedWidth(84)
        self.edit_hex.setPlaceholderText("RRGGBB")
        self.edit_hex.textEdited.connect(self._on_hex_edited)
        self.edit_hex.editingFinished.connect(lambda: self.color_committed.emit(self._hex))
        header.addWidget(self.edit_hex)

        btn_dialog = QPushButton(tr("Picker…"))
        btn_dialog.setToolTip(tr("Open full system color dialog"))
        btn_dialog.clicked.connect(self._open_color_dialog)
        header.addWidget(btn_dialog)
        root.addLayout(header)

        # Interactive 2D Hue-Saturation canvas + Value slider
        self.hs_canvas = _HueSatCanvas(self)
        self.hs_canvas.hs_changed.connect(self._on_hs_changed)
        root.addWidget(self.hs_canvas)

        val_row = QHBoxLayout()
        lbl_v = QLabel(tr("Intensity:"))
        lbl_v.setObjectName("MutedLabel")
        val_row.addWidget(lbl_v)
        self.slider_val = QSlider(Qt.Orientation.Horizontal)
        self.slider_val.setRange(0, 255)
        self.slider_val.setValue(255)
        self.slider_val.valueChanged.connect(self._on_val_changed)
        self.slider_val.sliderReleased.connect(lambda: self.color_committed.emit(self._hex))
        val_row.addWidget(self.slider_val, 1)
        root.addLayout(val_row)

        # Numeric R / G / B spinboxes
        rgb_row = QHBoxLayout()
        rgb_row.setSpacing(6)
        self.spin_r = self._make_channel_spin("R:", rgb_row)
        self.spin_g = self._make_channel_spin("G:", rgb_row)
        self.spin_b = self._make_channel_spin("B:", rgb_row)
        rgb_row.addStretch()
        root.addLayout(rgb_row)

        # Predefined g7kbd named colors
        lbl_presets = QLabel(tr("Built-in colors (g7kbd):"))
        lbl_presets.setObjectName("MutedLabel")
        root.addWidget(lbl_presets)

        preset_grid = QGridLayout()
        preset_grid.setSpacing(5)
        for idx, (cname, chex) in enumerate(NAMED_COLORS.items()):
            btn = self._create_swatch_button(chex, f"{cname} (#{chex})")
            preset_grid.addWidget(btn, idx // 7, idx % 7)
        root.addLayout(preset_grid)

        # Recent colors history
        lbl_rec = QLabel(tr("Recent history:"))
        lbl_rec.setObjectName("MutedLabel")
        root.addWidget(lbl_rec)

        self.recent_row = QHBoxLayout()
        self.recent_row.setSpacing(5)
        root.addLayout(self.recent_row)
        self.set_recent_colors(recent_colors or ["00BFFF", "FF0000", "00FF00", "FF6600", "FFFFFF"])

        self.set_hex_color(self._hex, emit=False)

    def _make_channel_spin(self, prefix: str, layout: QHBoxLayout) -> QSpinBox:
        lbl = QLabel(prefix)
        lbl.setObjectName("MutedLabel")
        layout.addWidget(lbl)
        sp = QSpinBox()
        sp.setRange(0, 255)
        sp.setFixedWidth(68)
        sp.valueChanged.connect(self._on_rgb_spin_changed)
        layout.addWidget(sp)
        return sp

    def _create_swatch_button(self, hex_code: str, tooltip: str) -> QPushButton:
        btn = QPushButton()
        btn.setFixedSize(24, 24)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.setStyleSheet(
            f"QPushButton {{ background-color: #{hex_code}; border: 1px solid #3C475C; border-radius: 5px; padding: 0px; }}"
            f"QPushButton:hover {{ border: 2px solid #FFFFFF; }}"
        )
        btn.clicked.connect(lambda _c=False, hx=hex_code: self._pick_swatch(hx))
        return btn

    def set_recent_colors(self, colors: list[str]) -> None:
        while self.recent_row.count():
            item = self.recent_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for hx in colors[:10]:
            try:
                norm = normalize_hex_color(hx)
            except ValueError:
                continue
            self.recent_row.addWidget(self._create_swatch_button(norm, tr("Recent #{hex}", hex=norm)))
        self.recent_row.addStretch()

    def set_title(self, title: str) -> None:
        self.lbl_title.setText(title)

    def hex_color(self) -> str:
        return self._hex

    def set_hex_color(self, hex_color: str, emit: bool = False) -> None:
        norm = normalize_hex_color(hex_color)
        self._hex = norm
        r, g, b = hex_to_rgb_tuple(norm)
        qc = QColor(r, g, b)
        h = qc.hsvHue()
        if h < 0:
            h = 0
        s = qc.hsvSaturation()
        v = qc.value()

        self._updating = True
        try:
            self.swatch_preview.setStyleSheet(
                f"background-color: #{norm}; border: 1px solid #4A5873; border-radius: 6px;"
            )
            if self.edit_hex.text().upper().lstrip("#") != norm:
                self.edit_hex.setText(norm)
            self.spin_r.setValue(r)
            self.spin_g.setValue(g)
            self.spin_b.setValue(b)
            self.slider_val.setValue(v)
            self.hs_canvas.set_hsv(h, s, v)
        finally:
            self._updating = False

        if emit:
            self.color_changed.emit(self._hex)

    def _pick_swatch(self, hex_code: str) -> None:
        self.set_hex_color(hex_code, emit=True)
        self.color_committed.emit(self._hex)

    def _on_hs_changed(self, hue: int, sat: int) -> None:
        if self._updating:
            return
        qc = QColor.fromHsv(hue, sat, self.slider_val.value())
        hx = rgb_tuple_to_hex(qc.red(), qc.green(), qc.blue())
        self.set_hex_color(hx, emit=True)

    def _on_val_changed(self, val: int) -> None:
        if self._updating:
            return
        r, g, b = hex_to_rgb_tuple(self._hex)
        qc = QColor(r, g, b)
        h = max(0, qc.hsvHue())
        s = qc.hsvSaturation()
        updated = QColor.fromHsv(h, s, val)
        hx = rgb_tuple_to_hex(updated.red(), updated.green(), updated.blue())
        self.set_hex_color(hx, emit=True)

    def _on_rgb_spin_changed(self) -> None:
        if self._updating:
            return
        hx = rgb_tuple_to_hex(self.spin_r.value(), self.spin_g.value(), self.spin_b.value())
        self.set_hex_color(hx, emit=True)

    def _on_hex_edited(self, text: str) -> None:
        if self._updating:
            return
        cleaned = text.strip().lstrip("#")
        if len(cleaned) == 6:
            try:
                norm = normalize_hex_color(cleaned)
                self.set_hex_color(norm, emit=True)
            except ValueError:
                pass

    def _open_color_dialog(self) -> None:
        r, g, b = hex_to_rgb_tuple(self._hex)
        chosen = QColorDialog.getColor(QColor(r, g, b), self, tr("Select RGB Color"))
        if chosen.isValid():
            hx = rgb_tuple_to_hex(chosen.red(), chosen.green(), chosen.blue())
            self.set_hex_color(hx, emit=True)
            self.color_committed.emit(self._hex)
