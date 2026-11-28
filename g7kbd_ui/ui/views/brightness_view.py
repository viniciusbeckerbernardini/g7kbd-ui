# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.7 Brightness & Fn+F10 Hotkey Configuration View."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import DEFAULT_HOTKEY_DIM_LEVELS
from g7kbd_ui.models.effects import brightness_to_dim, dim_to_brightness


class BrightnessView(QWidget):
    """Controls 0–100% brightness (mapped accurately to g7kbd dim 100..0), per-zone dimming, and Fn+F10 cycle."""

    request_apply_brightness = pyqtSignal(int, object)  # (brightness_percent, zones_set_or_None)
    request_save_hotkey_levels = pyqtSignal(list)  # list of dim ints 0..100
    preview_brightness_changed = pyqtSignal(int)

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._updating = False
        self._hotkey_dim_levels: list[int] = list(DEFAULT_HOTKEY_DIM_LEVELS)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(4, 4, 8, 12)
        root.setSpacing(14)

        # Card 1: Main Brightness & Per-Zone Dimming
        main_card = QFrame()
        main_card.setObjectName("Card")
        m_lay = QVBoxLayout(main_card)
        m_lay.setContentsMargins(16, 14, 16, 14)
        m_lay.setSpacing(10)

        lbl_title = QLabel(tr("Brightness Control (0% to 100%)"))
        lbl_title.setObjectName("CardTitle")
        m_lay.addWidget(lbl_title)

        lbl_sem = QLabel(
            tr(
                "The 'g7kbd dim' command uses attenuation percentage (dim 0 = 100% full brightness; dim 100 = off). This panel automatically maps intuitive Brightness (0%–100%) to exact g7kbd semantics."
            )
        )
        lbl_sem.setObjectName("MutedLabel")
        lbl_sem.setWordWrap(True)
        m_lay.addWidget(lbl_sem)

        # Presets row
        presets_row = QHBoxLayout()
        btn_max = QPushButton(tr("Maximum (100% / dim 0)"))
        btn_max.setObjectName("PrimaryButton")
        btn_max.clicked.connect(lambda: self._apply_preset(100))
        presets_row.addWidget(btn_max)

        btn_mid = QPushButton(tr("Medium (50% / dim 50)"))
        btn_mid.clicked.connect(lambda: self._apply_preset(50))
        presets_row.addWidget(btn_mid)

        btn_low = QPushButton(tr("Soft (25% / dim 75)"))
        btn_low.clicked.connect(lambda: self._apply_preset(25))
        presets_row.addWidget(btn_low)

        btn_off = QPushButton(tr("Off (0% / dim 100)"))
        btn_off.clicked.connect(lambda: self._apply_preset(0))
        presets_row.addWidget(btn_off)
        m_lay.addLayout(presets_row)

        # Slider + SpinBox + Zone Scope
        ctrl_row = QHBoxLayout()
        lbl_b = QLabel(tr("Target brightness:"))
        ctrl_row.addWidget(lbl_b)

        self.slider_brightness = QSlider(Qt.Orientation.Horizontal)
        self.slider_brightness.setRange(0, 100)
        self.slider_brightness.setValue(100)
        ctrl_row.addWidget(self.slider_brightness, 1)

        self.spin_brightness = QSpinBox()
        self.spin_brightness.setRange(0, 100)
        self.spin_brightness.setSuffix(" %")
        self.spin_brightness.setValue(100)
        ctrl_row.addWidget(self.spin_brightness)

        self.lbl_dim_equiv = QLabel("→ dim 0")
        self.lbl_dim_equiv.setObjectName("CodePill")
        ctrl_row.addWidget(self.lbl_dim_equiv)
        m_lay.addLayout(ctrl_row)

        scope_row = QHBoxLayout()
        lbl_scope = QLabel(tr("Apply brightness to:"))
        lbl_scope.setObjectName("MutedLabel")
        scope_row.addWidget(lbl_scope)

        self.combo_zone_scope = QComboBox()
        self.combo_zone_scope.addItem(tr("All Zones (all)"), userData="all")
        self.combo_zone_scope.addItem(tr("Zones Selected in Visualizer"), userData="selected")
        self.combo_zone_scope.addItem(tr("3 Main Zones (kb)"), userData="kb")
        self.combo_zone_scope.addItem(tr("Numpad Only"), userData="numpad")
        self.combo_zone_scope.currentIndexChanged.connect(self._update_cli_preview)
        scope_row.addWidget(self.combo_zone_scope)

        scope_row.addStretch()
        self.lbl_cmd_preview = QLabel("g7kbd dim 0")
        self.lbl_cmd_preview.setObjectName("CodePill")
        scope_row.addWidget(self.lbl_cmd_preview)

        btn_apply = QPushButton(tr("Apply Brightness"))
        btn_apply.setObjectName("PrimaryButton")
        btn_apply.clicked.connect(self._emit_apply)
        scope_row.addWidget(btn_apply)
        m_lay.addLayout(scope_row)

        root.addWidget(main_card)

        # Card 2: Fn+F10 Cycle Levels (`g7kbd-hotkeyd`)
        hk_card = QFrame()
        hk_card.setObjectName("Card")
        hk_lay = QVBoxLayout(hk_card)
        hk_lay.setContentsMargins(16, 14, 16, 14)
        hk_lay.setSpacing(10)

        hk_header = QHBoxLayout()
        lbl_hk_title = QLabel(tr("Fn+F10 Hotkey Brightness Cycle (g7kbd-hotkeyd)"))
        lbl_hk_title.setObjectName("CardTitle")
        hk_header.addWidget(lbl_hk_title)
        hk_header.addStretch()
        self.lbl_hk_status = QLabel("")
        self.lbl_hk_status.setObjectName("MutedLabel")
        hk_header.addWidget(self.lbl_hk_status)
        hk_lay.addLayout(hk_header)

        lbl_hk_desc = QLabel(
            tr(
                "The 'g7kbd-hotkey.service' daemon captures Fn+F10 (KEY_KBDILLUMTOGGLE) and cycles through the levels below. Default AWCC cycle: 100% → 50% → Off."
            )
        )
        lbl_hk_desc.setObjectName("MutedLabel")
        lbl_hk_desc.setWordWrap(True)
        hk_lay.addWidget(lbl_hk_desc)

        hk_mid = QHBoxLayout()
        self.list_hk_steps = QListWidget()
        self.list_hk_steps.setMaximumHeight(135)
        hk_mid.addWidget(self.list_hk_steps, 2)

        hk_controls = QVBoxLayout()
        add_step_row = QHBoxLayout()
        lbl_new = QLabel(tr("New level (Brightness %):"))
        lbl_new.setObjectName("MutedLabel")
        add_step_row.addWidget(lbl_new)

        self.spin_new_hk_bright = QSpinBox()
        self.spin_new_hk_bright.setRange(0, 100)
        self.spin_new_hk_bright.setSingleStep(10)
        self.spin_new_hk_bright.setSuffix(" %")
        self.spin_new_hk_bright.setValue(25)
        add_step_row.addWidget(self.spin_new_hk_bright)

        btn_hk_add = QPushButton(tr("+ Add Step"))
        btn_hk_add.clicked.connect(self._on_add_hk_level)
        add_step_row.addWidget(btn_hk_add)
        hk_controls.addLayout(add_step_row)

        hk_btns = QHBoxLayout()
        btn_hk_up = QPushButton(tr("↑ Move Up"))
        btn_hk_up.clicked.connect(lambda: self._move_hk_level(-1))
        hk_btns.addWidget(btn_hk_up)

        btn_hk_down = QPushButton(tr("↓ Move Down"))
        btn_hk_down.clicked.connect(lambda: self._move_hk_level(1))
        hk_btns.addWidget(btn_hk_down)

        btn_hk_del = QPushButton(tr("Remove"))
        btn_hk_del.clicked.connect(self._on_remove_hk_level)
        hk_btns.addWidget(btn_hk_del)

        btn_hk_def = QPushButton(tr("AWCC Default (100/50/0%)"))
        btn_hk_def.clicked.connect(self._reset_hk_levels)
        hk_btns.addWidget(btn_hk_def)
        hk_controls.addLayout(hk_btns)

        btn_save_hk = QPushButton(tr("Save Fn+F10 Cycle & Restart Daemon (PolicyKit)"))
        btn_save_hk.setObjectName("PrimaryButton")
        btn_save_hk.clicked.connect(
            lambda: self.request_save_hotkey_levels.emit(list(self._hotkey_dim_levels))
        )
        hk_controls.addWidget(btn_save_hk)
        hk_controls.addStretch()

        hk_mid.addLayout(hk_controls, 3)
        hk_lay.addLayout(hk_mid)

        root.addWidget(hk_card)
        root.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.slider_brightness.valueChanged.connect(self._on_slider_changed)
        self.spin_brightness.valueChanged.connect(self._on_spin_changed)
        self.refresh_hotkey_state()
        self._update_cli_preview()

    def refresh_hotkey_state(self) -> None:
        levels = self.controller.systemd_mgr.read_hotkey_dim_levels()
        self._hotkey_dim_levels = list(levels)
        daemon = self.controller.systemd_mgr.find_hotkey_daemon_path()
        if daemon:
            self.lbl_hk_status.setText(tr("Installed daemon: {path}", path=daemon))
        else:
            self.lbl_hk_status.setText(tr("g7kbd-hotkeyd not installed in /usr/local/bin yet"))
        self._rebuild_hk_list()

    def _rebuild_hk_list(self, select_row: int = 0) -> None:
        self.list_hk_steps.clear()
        for idx, dim_v in enumerate(self._hotkey_dim_levels):
            b_v = dim_to_brightness(dim_v)
            tag = tr(" (Off)") if b_v == 0 else (tr(" (Max)") if b_v == 100 else "")
            self.list_hk_steps.addItem(
                QListWidgetItem(
                    tr(
                        "Step {idx}: Brightness {b}%{tag}   [g7kbd dim {dim}]",
                        idx=idx + 1,
                        b=b_v,
                        tag=tag,
                        dim=dim_v,
                    )
                )
            )
        if self._hotkey_dim_levels:
            self.list_hk_steps.setCurrentRow(max(0, min(len(self._hotkey_dim_levels) - 1, select_row)))

    def _on_add_hk_level(self) -> None:
        if len(self._hotkey_dim_levels) >= 8:
            QMessageBox.warning(
                self, tr("Step Limit"), tr("The Fn+F10 cycle supports up to 8 levels.")
            )
            return
        dim_val = brightness_to_dim(self.spin_new_hk_bright.value())
        self._hotkey_dim_levels.append(dim_val)
        self._rebuild_hk_list(len(self._hotkey_dim_levels) - 1)

    def _on_remove_hk_level(self) -> None:
        if len(self._hotkey_dim_levels) <= 2:
            QMessageBox.information(
                self,
                tr("Minimum Levels"),
                tr("Keep at least 2 levels in the Fn+F10 cycle."),
            )
            return
        row = self.list_hk_steps.currentRow()
        if 0 <= row < len(self._hotkey_dim_levels):
            del self._hotkey_dim_levels[row]
            self._rebuild_hk_list(max(0, row - 1))

    def _move_hk_level(self, delta: int) -> None:
        row = self.list_hk_steps.currentRow()
        target = row + delta
        if 0 <= row < len(self._hotkey_dim_levels) and 0 <= target < len(self._hotkey_dim_levels):
            self._hotkey_dim_levels[row], self._hotkey_dim_levels[target] = (
                self._hotkey_dim_levels[target],
                self._hotkey_dim_levels[row],
            )
            self._rebuild_hk_list(target)

    def _reset_hk_levels(self) -> None:
        self._hotkey_dim_levels = list(DEFAULT_HOTKEY_DIM_LEVELS)
        self._rebuild_hk_list(0)

    def _resolve_zones_scope(self) -> set[int] | None:
        scope = str(self.combo_zone_scope.currentData())
        if scope == "all":
            return None
        if scope == "selected":
            return self.controller.zone_mgr.selected_zones
        if scope == "kb":
            return {0, 1, 2}
        if scope == "numpad":
            return {3}
        return None

    def _on_slider_changed(self, val: int) -> None:
        if self._updating:
            return
        self._updating = True
        self.spin_brightness.setValue(val)
        self._updating = False
        self._update_cli_preview()
        self.preview_brightness_changed.emit(val)

    def _on_spin_changed(self, val: int) -> None:
        if self._updating:
            return
        self._updating = True
        self.slider_brightness.setValue(val)
        self._updating = False
        self._update_cli_preview()
        self.preview_brightness_changed.emit(val)

    def _update_cli_preview(self) -> None:
        b = self.spin_brightness.value()
        dim_v = brightness_to_dim(b)
        self.lbl_dim_equiv.setText(f"→ dim {dim_v}")
        zones = self._resolve_zones_scope()
        argv = CommandBuilder.build_dim_args(
            brightness_percent=b,
            zones=zones,
            total_zones=self.controller.zone_mgr.zone_count,
        )
        self.lbl_cmd_preview.setText("g7kbd " + " ".join(argv))

    def _apply_preset(self, brightness_val: int) -> None:
        self.spin_brightness.setValue(brightness_val)
        self._emit_apply()

    def _emit_apply(self) -> None:
        self.request_apply_brightness.emit(
            self.spin_brightness.value(),
            self._resolve_zones_scope(),
        )
