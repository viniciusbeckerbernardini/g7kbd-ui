# SPDX-License-Identifier: AGPL-3.0-or-later
"""Interactive 4-Zone Dell G-Series RGB Keyboard Visualizer widget."""

from __future__ import annotations

import time

from PyQt6.QtCore import QPointF, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.effects_manager import EffectManager
from g7kbd_ui.core.zones import ZoneManager
from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import EFFECT_DEFINITIONS, ZONES_4
from g7kbd_ui.models.effects import KeyboardLightingConfig, ZoneConfig


class KeyboardDeckCanvas(QWidget):
    """Custom QPainter hardware representation of the Dell G-Series 4-zone keyboard."""

    zone_clicked = pyqtSignal(int, bool)  # (zone_index, multi_select_modifier)

    # Relative width weights of the 4 zones (Left, Middle, Right, Numpad)
    ZONE_WEIGHTS = (0.26, 0.26, 0.26, 0.22)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(185)
        self.setMaximumHeight(225)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

        self._config: KeyboardLightingConfig | None = None
        self._selected_zones: set[int] = {0, 1, 2, 3}
        self._hovered_zone: int | None = None
        self._zone_rects: dict[int, QRectF] = {}
        self._t0 = time.monotonic()

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(35)  # ~28 FPS smooth preview
        self._anim_timer.timeout.connect(self.update)
        self._anim_timer.start()

    def set_state(
        self,
        config: KeyboardLightingConfig,
        selected_zones: set[int],
    ) -> None:
        self._config = config
        self._selected_zones = set(selected_zones)
        self.update()

    def set_animation_enabled(self, enabled: bool) -> None:
        if enabled and not self._anim_timer.isActive():
            self._anim_timer.start()
        elif not enabled and self._anim_timer.isActive():
            self._anim_timer.stop()
            self.update()

    def _compute_layout(self) -> tuple[QRectF, dict[int, QRectF]]:
        pad_x = 12.0
        pad_y = 10.0
        deck = QRectF(pad_x, pad_y, max(200.0, self.width() - 2 * pad_x), self.height() - 2 * pad_y)

        inner_pad = 12.0
        gap_main = 6.0
        gap_numpad = 14.0  # Wider physical gap before numpad like real Dell G7 deck
        avail_w = deck.width() - 2 * inner_pad - 2 * gap_main - gap_numpad
        zone_h = deck.height() - 2 * inner_pad

        rects: dict[int, QRectF] = {}
        x = deck.left() + inner_pad
        y = deck.top() + inner_pad
        for idx, weight in enumerate(self.ZONE_WEIGHTS):
            zw = avail_w * weight
            rects[idx] = QRectF(x, y, zw, zone_h)
            x += zw + (gap_numpad if idx == 2 else gap_main)
        return deck, rects

    @staticmethod
    def _zone_badge_text(zcfg: ZoneConfig) -> str:
        if not zcfg.steps:
            return "Off"
        if len(zcfg.steps) > 1:
            return tr("Chain ({count} steps)", count=len(zcfg.steps))
        eff = zcfg.steps[0].effect
        short_map = {
            "color": "Solid",
            "pulse": "Pulse",
            "morph": "Morph",
            "breathe": "Breathe",
            "spectrum": "Spectrum",
            "rainbow": "Rainbow",
            "off": "Off",
        }
        return short_map.get(eff, EFFECT_DEFINITIONS[eff].cli_name.title())

    def _draw_keycap_grid(self, painter: QPainter, rect: QRectF, zone_idx: int, glow_color: QColor) -> None:
        """Draw subtle backlit keycap rows inside each zone."""
        rows = 6
        cols = 4 if zone_idx == 3 else 5
        margin_x = 8.0
        margin_y = 30.0
        bottom_reserve = 26.0
        grid_h = rect.height() - margin_y - bottom_reserve
        grid_w = rect.width() - 2 * margin_x
        if grid_h < 24 or grid_w < 24:
            return

        gap = 3.5
        cell_h = (grid_h - (rows - 1) * gap) / rows
        cell_w = (grid_w - (cols - 1) * gap) / cols

        cap_fill = QColor(17, 21, 29, 215)
        edge_alpha = max(35, min(210, int(glow_color.lightness() * 0.85) + 45))
        cap_pen = QPen(
            QColor(glow_color.red(), glow_color.green(), glow_color.blue(), edge_alpha),
            1.1,
        )
        painter.setBrush(QBrush(cap_fill))
        painter.setPen(cap_pen)

        for r in range(rows):
            y = rect.top() + margin_y + r * (cell_h + gap)
            # Spacebar in bottom row of middle zone!
            if zone_idx == 1 and r == rows - 1:
                sb_rect = QRectF(rect.left() + margin_x, y, grid_w, cell_h)
                painter.drawRoundedRect(sb_rect, 3.0, 3.0)
                continue
            for c in range(cols):
                x = rect.left() + margin_x + c * (cell_w + gap)
                painter.drawRoundedRect(QRectF(x, y, cell_w, cell_h), 3.0, 3.0)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        deck_rect, zone_rects = self._compute_layout()
        self._zone_rects = zone_rects

        # Outer anodized laptop keyboard deck
        deck_grad = QLinearGradient(deck_rect.topLeft(), deck_rect.bottomLeft())
        deck_grad.setColorAt(0.0, QColor("#181D27"))
        deck_grad.setColorAt(1.0, QColor("#10141C"))
        painter.setBrush(QBrush(deck_grad))
        painter.setPen(QPen(QColor("#2B3548"), 1.5))
        painter.drawRoundedRect(deck_rect, 14.0, 14.0)

        elapsed_ms = (time.monotonic() - self._t0) * 1000.0
        brightness = 100
        if self._config is not None and self._config.brightness_percent is not None:
            brightness = self._config.brightness_percent

        title_font = QFont(self.font())
        title_font.setPointSize(9)
        title_font.setBold(True)

        badge_font = QFont(self.font())
        badge_font.setPointSize(8)

        for idx in range(4):
            zrect = zone_rects[idx]
            zcfg = (
                self._config.zones.get(idx)
                if (self._config and idx in self._config.zones)
                else ZoneConfig(idx)
            )
            r, g, b = EffectManager.sample_zone_rgb(zcfg, elapsed_ms, brightness_percent=brightness)
            glow = QColor(r, g, b)

            is_selected = idx in self._selected_zones
            is_hovered = idx == self._hovered_zone

            # Ambient backlit surface gradient
            center = zrect.center()
            rad = QRadialGradient(center, max(zrect.width(), zrect.height()) * 0.75)
            rad.setColorAt(0.0, QColor(r, g, b, 135))
            rad.setColorAt(0.65, QColor(r, g, b, 58))
            rad.setColorAt(1.0, QColor(20, 25, 35, 220))

            path = QPainterPath()
            path.addRoundedRect(zrect, 9.0, 9.0)
            painter.fillPath(path, QBrush(rad))

            # Keycap matrix inside zone
            self._draw_keycap_grid(painter, zrect, idx, glow)

            # Zone selection / hover border
            if is_selected:
                border_pen = QPen(QColor("#3DAEE9"), 2.2)
            elif is_hovered:
                border_pen = QPen(QColor("#607394"), 1.6)
            else:
                border_pen = QPen(QColor("#2A3346"), 1.2)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(border_pen)
            painter.drawRoundedRect(zrect, 9.0, 9.0)

            # Top header label (Zone Name + selection dot)
            painter.setFont(title_font)
            painter.setPen(QColor("#ECF1F8") if is_selected else QColor("#A9B5C7"))
            header_rect = QRectF(zrect.left() + 9, zrect.top() + 6, zrect.width() - 18, 18)
            painter.drawText(
                header_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                ZONES_4[idx].short_label,
            )

            # Color indicator dot in top-right corner
            dot_center = QPointF(zrect.right() - 14, zrect.top() + 15)
            painter.setPen(QPen(QColor("#0B0E14"), 1.0))
            painter.setBrush(QBrush(glow))
            painter.drawEllipse(dot_center, 5.0, 5.0)

            # Bottom effect & hex pill
            painter.setFont(badge_font)
            badge_txt = f"{self._zone_badge_text(zcfg)}  #{r:02X}{g:02X}{b:02X}"
            footer_rect = QRectF(zrect.left() + 8, zrect.bottom() - 21, zrect.width() - 16, 16)
            painter.setPen(QColor("#D0DCF0") if is_selected else QColor("#8D9BB0"))
            painter.drawText(
                footer_rect,
                Qt.AlignmentFlag.AlignCenter,
                badge_txt,
            )

        painter.end()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        hovered = None
        for idx, r in self._zone_rects.items():
            if r.contains(pos):
                hovered = idx
                break
        if hovered != self._hovered_zone:
            self._hovered_zone = hovered
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered_zone = None
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            for idx, r in self._zone_rects.items():
                if r.contains(pos):
                    multi = bool(
                        event.modifiers()
                        & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
                    )
                    self.zone_clicked.emit(idx, multi)
                    return
        super().mousePressEvent(event)


class KeyboardVisualizerWidget(QFrame):
    """Complete 4-zone Dell keyboard preview card with group & individual zone selection controls."""

    selection_changed = pyqtSignal(set)

    def __init__(
        self,
        zone_mgr: ZoneManager,
        config: KeyboardLightingConfig,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.zone_mgr = zone_mgr
        self._config = config

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        # Header row: Title + Active selection summary + Hint
        top_row = QHBoxLayout()
        title = QLabel(tr("Live Preview — Dell G-Series Keyboard (4 RGB Zones)"))
        title.setObjectName("CardTitle")
        top_row.addWidget(title)
        top_row.addStretch()

        self.lbl_selection = QLabel()
        self.lbl_selection.setObjectName("MutedLabel")
        top_row.addWidget(self.lbl_selection)
        layout.addLayout(top_row)

        # Interactive 4-zone keyboard deck
        self.canvas = KeyboardDeckCanvas(self)
        self.canvas.zone_clicked.connect(self._on_canvas_zone_clicked)
        layout.addWidget(self.canvas)

        # Selector pills row
        pills_row = QHBoxLayout()
        pills_row.setSpacing(6)

        self._group_buttons: dict[str, QPushButton] = {}
        pill_specs = [
            ("all", tr("Full (all)")),
            ("kb", tr("Main (kb)")),
            ("numpad", tr("Numpad")),
            ("left", tr("Left")),
            ("middle", tr("Middle")),
            ("right", tr("Right")),
        ]
        for key, label in pill_specs:
            btn = QPushButton(label)
            btn.setObjectName("ZonePill")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked, k=key: self._on_pill_clicked(k))
            pills_row.addWidget(btn)
            self._group_buttons[key] = btn

        pills_row.addStretch()
        hint = QLabel(tr("Ctrl+Click: multi-zone select"))
        hint.setObjectName("MutedLabel")
        pills_row.addWidget(hint)
        layout.addLayout(pills_row)

        self.refresh_from_state(self._config)

    def _on_pill_clicked(self, key: str) -> None:
        if key in ("all", "kb", "numpad"):
            self.zone_mgr.select_group(key)
        else:
            idx_map = {"left": 0, "middle": 1, "right": 2}
            self.zone_mgr.select_single_zone(idx_map[key])
        self._sync_pills_and_canvas()
        self.selection_changed.emit(self.zone_mgr.selected_zones)

    def _on_canvas_zone_clicked(self, zone_index: int, multi: bool) -> None:
        if multi:
            self.zone_mgr.toggle_zone(zone_index)
        else:
            self.zone_mgr.select_single_zone(zone_index)
        self._sync_pills_and_canvas()
        self.selection_changed.emit(self.zone_mgr.selected_zones)

    def _sync_pills_and_canvas(self) -> None:
        mode = self.zone_mgr.selection_mode
        for key, btn in self._group_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(mode == key)
            btn.blockSignals(False)
        self.lbl_selection.setText(tr("Selected: {summary}", summary=self.zone_mgr.selection_summary()))
        self.canvas.set_state(self._config, self.zone_mgr.selected_zones)

    def refresh_from_state(self, config: KeyboardLightingConfig) -> None:
        self._config = config
        self._sync_pills_and_canvas()


class MiniKeyboardPreview(QWidget):
    """Compact 4-zone color bar used on Preset cards."""

    def __init__(self, config: KeyboardLightingConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self.setFixedHeight(26)
        self.setMinimumWidth(140)

    def set_config(self, config: KeyboardLightingConfig) -> None:
        self._config = config
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        gap = 5.0
        w = (self.width() - 3 * gap) / 4.0
        h = float(self.height() - 2)
        brightness = self._config.brightness_percent if self._config.brightness_percent is not None else 100
        for idx in range(4):
            zcfg = self._config.zones.get(idx, ZoneConfig(idx))
            # Sample at mid-animation offset so Morph/Rainbow presets show distinct rich colors
            r, g, b = EffectManager.sample_zone_rgb(zcfg, elapsed_ms=450.0, brightness_percent=brightness)
            rect = QRectF(idx * (w + gap), 1.0, w, h)
            painter.setBrush(QBrush(QColor(r, g, b)))
            painter.setPen(QPen(QColor("#2E384D"), 1.0))
            painter.drawRoundedRect(rect, 5.0, 5.0)
        painter.end()
