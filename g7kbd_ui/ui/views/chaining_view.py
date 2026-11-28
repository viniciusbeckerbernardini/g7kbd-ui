# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.6 Chained Animations View: Visual sequence builder for g7kbd '+' action chaining."""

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
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import EFFECT_DEFINITIONS, MAX_ACTIONS_PER_ZONE
from g7kbd_ui.models.effects import EffectStep
from g7kbd_ui.ui.widgets.color_picker import ColorPickerWidget
from g7kbd_ui.ui.widgets.timing_controls import TimingControlsWidget


class ChainingView(QWidget):
    """Visual step-by-step editor for chained animations (`+` syntax, max 7 hardware actions/zone)."""

    config_modified = pyqtSignal()
    request_apply_selected = pyqtSignal()
    request_apply_all = pyqtSignal()

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._steps: list[EffectStep] = []
        self._loading_step = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(4, 4, 8, 12)
        root.setSpacing(12)

        # Header & Hardware Action Capacity Meter
        cap_card = QFrame()
        cap_card.setObjectName("Card")
        cap_lay = QVBoxLayout(cap_card)
        cap_lay.setContentsMargins(16, 12, 16, 12)
        cap_lay.setSpacing(8)

        h_row = QHBoxLayout()
        lbl_title = QLabel(tr("Chained Animation Builder ('+' Chaining)"))
        lbl_title.setObjectName("CardTitle")
        h_row.addWidget(lbl_title)
        h_row.addStretch()

        self.lbl_zone_scope = QLabel("")
        self.lbl_zone_scope.setObjectName("MutedLabel")
        h_row.addWidget(self.lbl_zone_scope)
        cap_lay.addLayout(h_row)

        lbl_info = QLabel(
            tr(
                "Build looping multi-step effect sequences for selected zones. The AW-ELC controller supports up to ~7 internal actions per zone (Solid/Pulse/Off = 1 action; Morph/Breathe = 2 actions; Spectrum/Rainbow = 7 actions)."
            )
        )
        lbl_info.setObjectName("MutedLabel")
        lbl_info.setWordWrap(True)
        cap_lay.addWidget(lbl_info)

        meter_row = QHBoxLayout()
        lbl_m = QLabel(tr("Zone Capacity:"))
        lbl_m.setObjectName("MutedLabel")
        meter_row.addWidget(lbl_m)

        self.bar_actions = QProgressBar()
        self.bar_actions.setRange(0, MAX_ACTIONS_PER_ZONE)
        meter_row.addWidget(self.bar_actions, 1)

        self.lbl_action_count = QLabel(tr("{used} / {max_a} actions", used=1, max_a=MAX_ACTIONS_PER_ZONE))
        self.lbl_action_count.setObjectName("MutedLabel")
        meter_row.addWidget(self.lbl_action_count)
        cap_lay.addLayout(meter_row)
        root.addWidget(cap_card)

        # Two-column Sequence List + Step Editor
        mid_row = QHBoxLayout()
        mid_row.setSpacing(12)

        # Left: Ordered sequence list + add/reorder/delete
        list_card = QFrame()
        list_card.setObjectName("Card")
        l_lay = QVBoxLayout(list_card)
        l_lay.setContentsMargins(14, 12, 14, 12)
        l_lay.setSpacing(8)

        lbl_seq = QLabel(tr("Sequence Steps (looping)"))
        lbl_seq.setObjectName("CardTitle")
        l_lay.addWidget(lbl_seq)

        self.list_steps = QListWidget()
        self.list_steps.setMinimumWidth(260)
        self.list_steps.currentRowChanged.connect(self._on_step_selected)
        l_lay.addWidget(self.list_steps, 1)

        add_row = QHBoxLayout()
        self.combo_new_effect = QComboBox()
        for eff_key, defn in EFFECT_DEFINITIONS.items():
            self.combo_new_effect.addItem(
                tr("{label} ({count} act.)", label=defn.label, count=defn.hardware_actions),
                userData=eff_key,
            )
        add_row.addWidget(self.combo_new_effect, 1)

        btn_add = QPushButton(tr("+ Add Step"))
        btn_add.setObjectName("PrimaryButton")
        btn_add.clicked.connect(self._on_add_step)
        add_row.addWidget(btn_add)
        l_lay.addLayout(add_row)

        ord_row = QHBoxLayout()
        btn_up = QPushButton(tr("↑ Move Up"))
        btn_up.clicked.connect(lambda: self._move_step(-1))
        ord_row.addWidget(btn_up)

        btn_down = QPushButton(tr("↓ Move Down"))
        btn_down.clicked.connect(lambda: self._move_step(1))
        ord_row.addWidget(btn_down)

        btn_remove = QPushButton(tr("✕ Remove"))
        btn_remove.setObjectName("DangerButton")
        btn_remove.clicked.connect(self._on_remove_step)
        ord_row.addWidget(btn_remove)
        l_lay.addLayout(ord_row)

        mid_row.addWidget(list_card, 2)

        # Right: Step Inspector
        edit_card = QFrame()
        edit_card.setObjectName("Card")
        e_lay = QVBoxLayout(edit_card)
        e_lay.setContentsMargins(14, 12, 14, 12)
        e_lay.setSpacing(10)

        top_edit = QHBoxLayout()
        self.lbl_step_header = QLabel(tr("Configure Selected Step"))
        self.lbl_step_header.setObjectName("CardTitle")
        top_edit.addWidget(self.lbl_step_header)
        top_edit.addStretch()

        lbl_eff = QLabel(tr("Effect:"))
        lbl_eff.setObjectName("MutedLabel")
        top_edit.addWidget(lbl_eff)

        self.combo_step_effect = QComboBox()
        for eff_key, defn in EFFECT_DEFINITIONS.items():
            self.combo_step_effect.addItem(
                tr("{label} ({count} act.)", label=defn.label, count=defn.hardware_actions),
                userData=eff_key,
            )
        self.combo_step_effect.currentIndexChanged.connect(self._on_step_effect_changed)
        top_edit.addWidget(self.combo_step_effect)
        e_lay.addLayout(top_edit)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(10)
        self.step_picker_1 = ColorPickerWidget(
            tr("Color 1"), "FF0000", self.controller.preset_mgr.recent_colors
        )
        self.step_picker_1.color_changed.connect(self._on_step_params_edited)
        pick_row.addWidget(self.step_picker_1, 1)

        self.step_picker_2 = ColorPickerWidget(
            tr("Color 2"), "0000FF", self.controller.preset_mgr.recent_colors
        )
        self.step_picker_2.color_changed.connect(self._on_step_params_edited)
        pick_row.addWidget(self.step_picker_2, 1)
        e_lay.addLayout(pick_row)

        self.step_timing = TimingControlsWidget(tr("Step Timing"))
        self.step_timing.timing_changed.connect(lambda _p, _t: self._on_step_params_edited())
        e_lay.addWidget(self.step_timing)

        self.lbl_step_no_params = QLabel(
            tr("This step does not require color selection or timing parameters.")
        )
        self.lbl_step_no_params.setObjectName("MutedLabel")
        e_lay.addWidget(self.lbl_step_no_params)
        e_lay.addStretch()

        mid_row.addWidget(edit_card, 3)
        root.addLayout(mid_row)

        # CLI Chaining Syntax Preview + Apply Buttons
        footer_card = QFrame()
        footer_card.setObjectName("Card")
        f_lay = QVBoxLayout(footer_card)
        f_lay.setContentsMargins(16, 12, 16, 12)
        f_lay.setSpacing(8)

        syn_row = QHBoxLayout()
        lbl_syn = QLabel(tr("Generated chaining syntax:"))
        lbl_syn.setObjectName("MutedLabel")
        syn_row.addWidget(lbl_syn)

        self.lbl_chain_syntax = QLabel("")
        self.lbl_chain_syntax.setObjectName("CodePill")
        self.lbl_chain_syntax.setWordWrap(True)
        syn_row.addWidget(self.lbl_chain_syntax, 1)
        f_lay.addLayout(syn_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_sel = QPushButton(tr("Apply Sequence to Selected Zones"))
        btn_sel.clicked.connect(self.request_apply_selected.emit)
        btn_row.addWidget(btn_sel)

        btn_all = QPushButton(tr("Apply Full Configuration"))
        btn_all.setObjectName("PrimaryButton")
        btn_all.clicked.connect(self.request_apply_all.emit)
        btn_row.addWidget(btn_all)
        f_lay.addLayout(btn_row)

        root.addWidget(footer_card)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.load_from_selected_zone()

    def _used_actions(self) -> int:
        return sum(s.hardware_action_count for s in self._steps)

    def load_from_selected_zone(self) -> None:
        self.lbl_zone_scope.setText(
            tr("Target zone: {summary}", summary=self.controller.zone_mgr.selection_summary())
        )
        zcfg = self.controller.zone_mgr.representative_zone_config(self.controller.working_config)
        self._steps = [s.clone() for s in zcfg.steps]
        if not self._steps:
            self._steps = [EffectStep("color", ["FF0000"])]
        self._rebuild_list(select_index=0)

    def _format_step_item(self, idx: int, step: EffectStep) -> str:
        defn = step.definition
        cols = " → ".join(f"#{c}" for c in step.colors)
        timing = (
            tr(" | {period}ms, tempo {tempo}", period=step.period_ms, tempo=step.tempo)
            if defn.supports_timing
            else ""
        )
        col_part = f" [{cols}]" if cols else ""
        return tr(
            "{idx}. {label}{col_part}{timing}  ({count} act.)",
            idx=idx + 1,
            label=defn.label,
            col_part=col_part,
            timing=timing,
            count=step.hardware_action_count,
        )

    def _rebuild_list(self, select_index: int = 0) -> None:
        self.list_steps.blockSignals(True)
        self.list_steps.clear()
        for idx, s in enumerate(self._steps):
            self.list_steps.addItem(QListWidgetItem(self._format_step_item(idx, s)))
        self.list_steps.blockSignals(False)

        if self._steps:
            clamped = max(0, min(len(self._steps) - 1, select_index))
            self.list_steps.setCurrentRow(clamped)
            self._on_step_selected(clamped)
        self._refresh_meter_and_syntax()

    def _refresh_meter_and_syntax(self) -> None:
        used = self._used_actions()
        self.bar_actions.setValue(min(MAX_ACTIONS_PER_ZONE, used))
        self.lbl_action_count.setText(
            tr("{used} / {max_a} actions used", used=used, max_a=MAX_ACTIONS_PER_ZONE)
        )

        try:
            argv = CommandBuilder.build_set_args(
                self.controller.working_config,
                active_zones=self.controller.zone_mgr.selected_zones,
                total_zones=self.controller.zone_mgr.zone_count,
            )
            self.lbl_chain_syntax.setText("g7kbd " + " ".join(argv))
        except ValueError as exc:
            self.lbl_chain_syntax.setText(str(exc))

    def _commit_steps_to_working_config(self) -> None:
        self.controller.zone_mgr.apply_steps_to_selected(
            self.controller.working_config,
            self._steps,
        )
        self._refresh_meter_and_syntax()
        self.config_modified.emit()

    def _on_step_selected(self, row: int) -> None:
        if not (0 <= row < len(self._steps)):
            return
        step = self._steps[row]
        self._loading_step = True
        try:
            self.lbl_step_header.setText(tr("Editing Step #{num}", num=row + 1))
            idx = self.combo_step_effect.findData(step.effect)
            if idx >= 0:
                self.combo_step_effect.setCurrentIndex(idx)
            if len(step.colors) >= 1:
                self.step_picker_1.set_hex_color(step.colors[0], emit=False)
            if len(step.colors) >= 2:
                self.step_picker_2.set_hex_color(step.colors[1], emit=False)
            self.step_timing.set_values(step.period_ms, step.tempo, emit=False)
            self._sync_step_editor_visibility(step.effect)
        finally:
            self._loading_step = False

    def _sync_step_editor_visibility(self, eff: str) -> None:
        defn = EFFECT_DEFINITIONS[eff]
        if defn.color_count == 0:
            self.step_picker_1.hide()
            self.step_picker_2.hide()
        elif defn.color_count == 1:
            self.step_picker_1.set_title(tr("Step Color"))
            self.step_picker_1.show()
            self.step_picker_2.hide()
        else:
            self.step_picker_1.set_title(tr("Start Color"))
            self.step_picker_2.set_title(tr("End Color"))
            self.step_picker_1.show()
            self.step_picker_2.show()

        self.step_timing.setVisible(defn.supports_timing)
        self.lbl_step_no_params.setVisible(defn.color_count == 0 and not defn.supports_timing)

    def _on_add_step(self) -> None:
        eff_key = str(self.combo_new_effect.currentData())
        defn = EFFECT_DEFINITIONS[eff_key]
        used = self._used_actions()
        if used + defn.hardware_actions > MAX_ACTIONS_PER_ZONE:
            QMessageBox.warning(
                self,
                tr("Zone Action Limit Reached"),
                tr(
                    "Cannot add '{label}' ({act} action(s)): sequence would reach {total} actions, exceeding the {max_a}-action per-zone AW-ELC hardware limit.",
                    label=defn.label,
                    act=defn.hardware_actions,
                    total=used + defn.hardware_actions,
                    max_a=MAX_ACTIONS_PER_ZONE,
                ),
            )
            return

        new_step = EffectStep(eff_key, [])
        self._steps.append(new_step)
        self._commit_steps_to_working_config()
        self._rebuild_list(select_index=len(self._steps) - 1)

    def _on_remove_step(self) -> None:
        row = self.list_steps.currentRow()
        if len(self._steps) <= 1:
            QMessageBox.information(
                self,
                tr("Minimum Step Required"),
                tr("A zone must keep at least 1 step in its sequence."),
            )
            return
        if 0 <= row < len(self._steps):
            del self._steps[row]
            self._commit_steps_to_working_config()
            self._rebuild_list(select_index=max(0, row - 1))

    def _move_step(self, delta: int) -> None:
        row = self.list_steps.currentRow()
        target = row + delta
        if not (0 <= row < len(self._steps) and 0 <= target < len(self._steps)):
            return
        self._steps[row], self._steps[target] = self._steps[target], self._steps[row]
        self._commit_steps_to_working_config()
        self._rebuild_list(select_index=target)

    def _on_step_effect_changed(self) -> None:
        if self._loading_step:
            return
        row = self.list_steps.currentRow()
        if not (0 <= row < len(self._steps)):
            return
        new_eff = str(self.combo_step_effect.currentData())
        new_defn = EFFECT_DEFINITIONS[new_eff]
        other_actions = sum(
            s.hardware_action_count for idx, s in enumerate(self._steps) if idx != row
        )
        if other_actions + new_defn.hardware_actions > MAX_ACTIONS_PER_ZONE:
            QMessageBox.warning(
                self,
                tr("Action Limit Exceeded"),
                tr(
                    "Changing this step to '{label}' would exceed the {max_a}-action per-zone limit.",
                    label=new_defn.label,
                    max_a=MAX_ACTIONS_PER_ZONE,
                ),
            )
            # Revert combo selection
            self._loading_step = True
            old_idx = self.combo_step_effect.findData(self._steps[row].effect)
            if old_idx >= 0:
                self.combo_step_effect.setCurrentIndex(old_idx)
            self._loading_step = False
            return

        self._sync_step_editor_visibility(new_eff)
        self._on_step_params_edited()

    def _on_step_params_edited(self) -> None:
        if self._loading_step:
            return
        row = self.list_steps.currentRow()
        if not (0 <= row < len(self._steps)):
            return
        eff = str(self.combo_step_effect.currentData())
        defn = EFFECT_DEFINITIONS[eff]
        cols: list[str] = []
        if defn.color_count >= 1:
            cols.append(self.step_picker_1.hex_color())
        if defn.color_count >= 2:
            cols.append(self.step_picker_2.hex_color())
        p, t = self.step_timing.values()
        self._steps[row] = EffectStep(eff, cols, p, t)

        item = self.list_steps.item(row)
        if item is not None:
            item.setText(self._format_step_item(row, self._steps[row]))
        self._commit_steps_to_working_config()
