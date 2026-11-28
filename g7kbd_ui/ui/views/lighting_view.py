# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.2–5.5 Lighting Studio View: Effect selection, dynamic per-effect parameters, color pickers, and timing."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import (
    DEFAULT_PERIOD_MS,
    DEFAULT_TEMPO,
    EFFECT_DEFINITIONS,
    MAX_PERIOD_MS,
    MAX_TEMPO,
    MIN_PERIOD_MS,
    MIN_TEMPO,
)
from g7kbd_ui.models.effects import EffectStep
from g7kbd_ui.ui.widgets.color_picker import ColorPickerWidget
from g7kbd_ui.ui.widgets.timing_controls import TimingControlsWidget


class LightingView(QWidget):
    """Configures colors, effects, and timing for the selected zone(s) or full keyboard."""

    config_modified = pyqtSignal()
    request_apply_selected = pyqtSignal()
    request_apply_all = pyqtSignal()

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._loading = False
        self._current_effect = "color"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(4, 4, 8, 12)
        root.setSpacing(12)

        # Effect Selection Card
        fx_card = QFrame()
        fx_card.setObjectName("Card")
        fx_lay = QVBoxLayout(fx_card)
        fx_lay.setContentsMargins(16, 12, 16, 12)
        fx_lay.setSpacing(8)

        fx_header = QHBoxLayout()
        lbl_fx = QLabel(tr("1. Choose RGB Effect"))
        lbl_fx.setObjectName("CardTitle")
        fx_header.addWidget(lbl_fx)
        fx_header.addStretch()

        self.lbl_target_zones = QLabel("")
        self.lbl_target_zones.setObjectName("MutedLabel")
        fx_header.addWidget(self.lbl_target_zones)
        fx_lay.addLayout(fx_header)

        btn_grid = QGridLayout()
        btn_grid.setSpacing(8)
        self.fx_group = QButtonGroup(self)
        self.fx_group.setExclusive(True)
        self._fx_buttons: dict[str, QPushButton] = {}

        for idx, (eff_key, defn) in enumerate(EFFECT_DEFINITIONS.items()):
            btn = QPushButton(defn.label)
            btn.setObjectName("ZonePill")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _c=False, k=eff_key: self._on_effect_chosen(k))
            self.fx_group.addButton(btn)
            self._fx_buttons[eff_key] = btn
            btn_grid.addWidget(btn, idx // 4, idx % 4)
        fx_lay.addLayout(btn_grid)

        self.lbl_fx_desc = QLabel("")
        self.lbl_fx_desc.setObjectName("MutedLabel")
        self.lbl_fx_desc.setWordWrap(True)
        fx_lay.addWidget(self.lbl_fx_desc)
        root.addWidget(fx_card)

        # Dynamic Parameters Area (only shows controls supported by the chosen effect!)
        self.params_card = QFrame()
        self.params_card.setObjectName("Card")
        p_lay = QVBoxLayout(self.params_card)
        p_lay.setContentsMargins(16, 12, 16, 12)
        p_lay.setSpacing(10)

        lbl_params = QLabel(tr("2. Effect Parameters"))
        lbl_params.setObjectName("CardTitle")
        p_lay.addWidget(lbl_params)

        colors_row = QHBoxLayout()
        colors_row.setSpacing(12)

        self.picker_primary = ColorPickerWidget(
            title=tr("Primary Color"),
            initial_hex="00BFFF",
            recent_colors=self.controller.preset_mgr.recent_colors,
        )
        self.picker_primary.color_changed.connect(self._on_params_changed)
        self.picker_primary.color_committed.connect(self._on_color_committed)
        colors_row.addWidget(self.picker_primary, 1)

        self.picker_secondary = ColorPickerWidget(
            title=tr("End Color (Morph)"),
            initial_hex="FF00FF",
            recent_colors=self.controller.preset_mgr.recent_colors,
        )
        self.picker_secondary.color_changed.connect(self._on_params_changed)
        self.picker_secondary.color_committed.connect(self._on_color_committed)
        colors_row.addWidget(self.picker_secondary, 1)

        p_lay.addLayout(colors_row)

        self.timing_widget = TimingControlsWidget(title=tr("Effect Speed & Timing"))
        self.timing_widget.timing_changed.connect(lambda _p, _t: self._on_params_changed())
        p_lay.addWidget(self.timing_widget)

        self.lbl_no_params = QLabel(
            tr("This effect does not require manual color selection or timing parameters.")
        )
        self.lbl_no_params.setObjectName("MutedLabel")
        p_lay.addWidget(self.lbl_no_params)
        root.addWidget(self.params_card)

        # Global Invocation Defaults (`--period` & `--tempo`) + Command Preview + Apply Bar
        bottom_card = QFrame()
        bottom_card.setObjectName("Card")
        b_lay = QVBoxLayout(bottom_card)
        b_lay.setContentsMargins(16, 12, 16, 12)
        b_lay.setSpacing(10)

        def_row = QHBoxLayout()
        lbl_def = QLabel(tr("Global invocation defaults (--period / --tempo):"))
        lbl_def.setObjectName("MutedLabel")
        def_row.addWidget(lbl_def)

        self.spin_def_period = QSpinBox()
        self.spin_def_period.setRange(MIN_PERIOD_MS, MAX_PERIOD_MS)
        self.spin_def_period.setSingleStep(100)
        self.spin_def_period.setSuffix(" ms")
        self.spin_def_period.setValue(DEFAULT_PERIOD_MS)
        self.spin_def_period.valueChanged.connect(self._on_defaults_changed)
        def_row.addWidget(self.spin_def_period)

        self.spin_def_tempo = QSpinBox()
        self.spin_def_tempo.setRange(MIN_TEMPO, MAX_TEMPO)
        self.spin_def_tempo.setValue(DEFAULT_TEMPO)
        self.spin_def_tempo.valueChanged.connect(self._on_defaults_changed)
        def_row.addWidget(self.spin_def_tempo)

        btn_def_reset = QPushButton(tr("Reset Defaults"))
        btn_def_reset.clicked.connect(self._reset_global_defaults)
        def_row.addWidget(btn_def_reset)
        def_row.addStretch()
        b_lay.addLayout(def_row)

        cmd_row = QHBoxLayout()
        lbl_cmd_cap = QLabel(tr("Generated CLI syntax:"))
        lbl_cmd_cap.setObjectName("MutedLabel")
        cmd_row.addWidget(lbl_cmd_cap)

        self.lbl_cli_preview = QLabel("g7kbd set all=color:00bfff")
        self.lbl_cli_preview.setObjectName("CodePill")
        self.lbl_cli_preview.setWordWrap(True)
        cmd_row.addWidget(self.lbl_cli_preview, 1)
        b_lay.addLayout(cmd_row)

        act_row = QHBoxLayout()
        act_row.addStretch()

        self.btn_apply_sel = QPushButton(tr("Apply to Selected Zones"))
        self.btn_apply_sel.clicked.connect(self.request_apply_selected.emit)
        act_row.addWidget(self.btn_apply_sel)

        self.btn_apply_all = QPushButton(tr("Apply Full Configuration (4 Zones)"))
        self.btn_apply_all.setObjectName("PrimaryButton")
        self.btn_apply_all.clicked.connect(self.request_apply_all.emit)
        act_row.addWidget(self.btn_apply_all)
        b_lay.addLayout(act_row)

        root.addWidget(bottom_card)
        root.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.load_from_selected_zone()

    def load_from_selected_zone(self) -> None:
        """Populate controls from the representative selected zone without overwriting other zones."""
        self._loading = True
        try:
            self.lbl_target_zones.setText(
                tr("Editing: {summary}", summary=self.controller.zone_mgr.selection_summary())
            )
            zcfg = self.controller.zone_mgr.representative_zone_config(
                self.controller.working_config
            )
            step = zcfg.steps[0] if zcfg.steps else EffectStep("color", ["00BFFF"])
            self._current_effect = step.effect

            for k, btn in self._fx_buttons.items():
                btn.setChecked(k == step.effect)

            if len(step.colors) >= 1:
                self.picker_primary.set_hex_color(step.colors[0], emit=False)
            if len(step.colors) >= 2:
                self.picker_secondary.set_hex_color(step.colors[1], emit=False)

            self.timing_widget.set_values(step.period_ms, step.tempo, emit=False)
            self.spin_def_period.setValue(self.controller.working_config.defaults.period_ms)
            self.spin_def_tempo.setValue(self.controller.working_config.defaults.tempo)
            self._update_parameter_visibility()
            self._refresh_cli_preview()
        finally:
            self._loading = False

    def _update_parameter_visibility(self) -> None:
        defn = EFFECT_DEFINITIONS[self._current_effect]
        self.lbl_fx_desc.setText(defn.description)

        if defn.color_count == 0:
            self.picker_primary.hide()
            self.picker_secondary.hide()
        elif defn.color_count == 1:
            self.picker_primary.set_title(tr("Effect Color"))
            self.picker_primary.show()
            self.picker_secondary.hide()
        else:
            self.picker_primary.set_title(tr("Start Color"))
            self.picker_secondary.set_title(tr("End Color"))
            self.picker_primary.show()
            self.picker_secondary.show()

        self.timing_widget.setVisible(defn.supports_timing)
        self.lbl_no_params.setVisible(defn.color_count == 0 and not defn.supports_timing)

    def _on_effect_chosen(self, effect_key: str) -> None:
        if self._loading:
            return
        self._current_effect = effect_key
        self._update_parameter_visibility()
        self._on_params_changed()

    def _on_color_committed(self, hex_code: str) -> None:
        recents = self.controller.preset_mgr.record_color(hex_code)
        self.picker_primary.set_recent_colors(recents)
        self.picker_secondary.set_recent_colors(recents)

    def _on_defaults_changed(self) -> None:
        if self._loading:
            return
        self.controller.working_config.defaults.period_ms = self.spin_def_period.value()
        self.controller.working_config.defaults.tempo = self.spin_def_tempo.value()
        self._refresh_cli_preview()
        self.config_modified.emit()

    def _reset_global_defaults(self) -> None:
        self.spin_def_period.setValue(DEFAULT_PERIOD_MS)
        self.spin_def_tempo.setValue(DEFAULT_TEMPO)

    def _on_params_changed(self) -> None:
        if self._loading:
            return
        defn = EFFECT_DEFINITIONS[self._current_effect]
        colors: list[str] = []
        if defn.color_count >= 1:
            colors.append(self.picker_primary.hex_color())
        if defn.color_count >= 2:
            colors.append(self.picker_secondary.hex_color())

        period_ms, tempo = self.timing_widget.values()
        step = EffectStep(
            effect=self._current_effect,
            colors=colors,
            period_ms=period_ms,
            tempo=tempo,
        )
        self.controller.zone_mgr.apply_steps_to_selected(
            self.controller.working_config,
            [step],
        )
        self._refresh_cli_preview()
        self.config_modified.emit()

    def _refresh_cli_preview(self) -> None:
        try:
            argv = CommandBuilder.build_set_args(
                self.controller.working_config,
                active_zones=None,
                total_zones=self.controller.zone_mgr.zone_count,
            )
            self.lbl_cli_preview.setText("g7kbd " + " ".join(argv))
        except ValueError as exc:
            self.lbl_cli_preview.setText(tr("Validation error: {err}", err=exc))
