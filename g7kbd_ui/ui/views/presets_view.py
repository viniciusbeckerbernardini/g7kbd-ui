# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.8 Presets View: Save, apply, edit, delete, import, and export custom & built-in presets."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.controller import AppController
from g7kbd_ui.core.presets_manager import Preset
from g7kbd_ui.i18n import tr
from g7kbd_ui.ui.widgets.keyboard_visualizer import MiniKeyboardPreview


class PresetsView(QWidget):
    """Preset library managing built-in factory presets and user JSON presets."""

    request_apply_preset = pyqtSignal(str)  # preset_id
    preset_loaded_to_editor = pyqtSignal()

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        self.root_layout = QVBoxLayout(content)
        self.root_layout.setContentsMargins(4, 4, 8, 12)
        self.root_layout.setSpacing(12)

        # Save New Preset Card
        save_card = QFrame()
        save_card.setObjectName("Card")
        s_lay = QVBoxLayout(save_card)
        s_lay.setContentsMargins(16, 12, 16, 12)
        s_lay.setSpacing(8)

        h_row = QHBoxLayout()
        lbl_title = QLabel(tr("Save Current Configuration as Preset"))
        lbl_title.setObjectName("CardTitle")
        h_row.addWidget(lbl_title)
        h_row.addStretch()

        lbl_path = QLabel(tr("Local file: {path}", path=self.controller.preset_mgr.storage_path))
        lbl_path.setObjectName("MutedLabel")
        lbl_path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lbl_path.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        h_row.addWidget(lbl_path, 1)
        s_lay.addLayout(h_row)

        form_row = QHBoxLayout()
        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText(tr("Preset name (e.g. My Night Setup)"))
        form_row.addWidget(self.edit_name, 2)

        self.edit_desc = QLineEdit()
        self.edit_desc.setPlaceholderText(tr("Optional description"))
        form_row.addWidget(self.edit_desc, 3)

        self.chk_include_bright = QCheckBox(tr("Save brightness"))
        self.chk_include_bright.setChecked(True)
        form_row.addWidget(self.chk_include_bright)

        btn_save = QPushButton(tr("+ Save Preset"))
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._on_save_new_preset)
        form_row.addWidget(btn_save)

        btn_import = QPushButton(tr("Import JSON…"))
        btn_import.clicked.connect(self._on_import_preset)
        form_row.addWidget(btn_import)
        s_lay.addLayout(form_row)
        self.root_layout.addWidget(save_card)

        # Dynamic container for Preset Cards
        self.cards_container = QVBoxLayout()
        self.cards_container.setSpacing(10)
        self.root_layout.addLayout(self.cards_container)
        self.root_layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.rebuild_preset_cards()

    def rebuild_preset_cards(self) -> None:
        while self.cards_container.count():
            item = self.cards_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for preset in self.controller.preset_mgr.all_presets():
            self.cards_container.addWidget(self._build_card(preset))

    def _build_card(self, preset: Preset) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        top = QHBoxLayout()
        badge = tr("Built-in") if preset.builtin else tr("Custom")
        lbl_name = QLabel(f"{preset.name}   [{badge}]")
        lbl_name.setObjectName("CardTitle")
        top.addWidget(lbl_name)
        top.addStretch()

        mini = MiniKeyboardPreview(preset.config)
        mini.setFixedWidth(180)
        top.addWidget(mini)
        lay.addLayout(top)

        if preset.description:
            lbl_d = QLabel(preset.description)
            lbl_d.setObjectName("MutedLabel")
            lbl_d.setWordWrap(True)
            lay.addWidget(lbl_d)

        info_row = QHBoxLayout()
        b_txt = (
            tr(" • Brightness: {val}%", val=preset.config.brightness_percent)
            if preset.config.brightness_percent is not None
            else ""
        )
        lbl_sum = QLabel(tr("Summary: {summary}{b_txt}", summary=preset.config.summary_label(), b_txt=b_txt))
        lbl_sum.setObjectName("MutedLabel")
        lbl_sum.setWordWrap(True)
        lbl_sum.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        info_row.addWidget(lbl_sum, 1)

        btn_load = QPushButton(tr("Load into Editor"))
        btn_load.clicked.connect(lambda _c=False, pid=preset.id: self._on_load_into_editor(pid))
        info_row.addWidget(btn_load)

        btn_export = QPushButton(tr("Export"))
        btn_export.clicked.connect(lambda _c=False, pid=preset.id: self._on_export_preset(pid))
        info_row.addWidget(btn_export)

        if not preset.builtin:
            btn_overwrite = QPushButton(tr("Overwrite with Current"))
            btn_overwrite.setToolTip(
                tr("Update this preset with the configuration currently in the visualizer")
            )
            btn_overwrite.clicked.connect(
                lambda _c=False, pid=preset.id: self._on_overwrite_preset(pid)
            )
            info_row.addWidget(btn_overwrite)

            btn_rename = QPushButton(tr("Rename"))
            btn_rename.clicked.connect(lambda _c=False, pid=preset.id: self._on_rename_preset(pid))
            info_row.addWidget(btn_rename)

            btn_del = QPushButton(tr("Delete"))
            btn_del.setObjectName("DangerButton")
            btn_del.clicked.connect(lambda _c=False, pid=preset.id: self._on_delete_preset(pid))
            info_row.addWidget(btn_del)

        btn_apply = QPushButton(tr("Apply Preset"))
        btn_apply.setObjectName("PrimaryButton")
        btn_apply.clicked.connect(lambda _c=False, pid=preset.id: self.request_apply_preset.emit(pid))
        info_row.addWidget(btn_apply)

        lay.addLayout(info_row)
        return card

    def _on_save_new_preset(self) -> None:
        name = self.edit_name.text().strip()
        if not name:
            QMessageBox.warning(self, tr("Name Required"), tr("Enter a name to save the preset."))
            return
        cfg = self.controller.working_config.clone()
        if not self.chk_include_bright.isChecked():
            cfg.brightness_percent = None
        try:
            self.controller.preset_mgr.create_preset(
                name=name,
                config=cfg,
                description=self.edit_desc.text().strip(),
            )
        except ValueError as exc:
            QMessageBox.critical(self, tr("Error Saving Preset"), str(exc))
            return

        self.edit_name.clear()
        self.edit_desc.clear()
        self.rebuild_preset_cards()

    def _on_load_into_editor(self, preset_id: str) -> None:
        preset = self.controller.preset_mgr.get_preset(preset_id)
        if preset is None:
            return
        self.controller.working_config = preset.config.clone()
        self.controller.zone_mgr.select_group("all")
        self.preset_loaded_to_editor.emit()

    def _on_overwrite_preset(self, preset_id: str) -> None:
        preset = self.controller.preset_mgr.get_preset(preset_id)
        if preset is None or preset.builtin:
            return
        ans = QMessageBox.question(
            self,
            tr("Update Preset"),
            tr(
                "Overwrite preset '{name}' with the current visualizer configuration?",
                name=preset.name,
            ),
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.controller.preset_mgr.update_preset(
                preset_id,
                config=self.controller.working_config.clone(),
            )
            self.rebuild_preset_cards()

    def _on_rename_preset(self, preset_id: str) -> None:
        preset = self.controller.preset_mgr.get_preset(preset_id)
        if preset is None or preset.builtin:
            return
        new_name, ok = QInputDialog.getText(
            self, tr("Rename Preset"), tr("New preset name:"), text=preset.name
        )
        if ok and new_name.strip():
            new_desc, ok2 = QInputDialog.getText(
                self, tr("Preset Description"), tr("Description:"), text=preset.description
            )
            self.controller.preset_mgr.update_preset(
                preset_id,
                name=new_name.strip(),
                description=new_desc.strip() if ok2 else preset.description,
            )
            self.rebuild_preset_cards()

    def _on_delete_preset(self, preset_id: str) -> None:
        preset = self.controller.preset_mgr.get_preset(preset_id)
        if preset is None or preset.builtin:
            return
        ans = QMessageBox.question(
            self,
            tr("Delete Preset"),
            tr("Are you sure you want to delete preset '{name}'?", name=preset.name),
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.controller.preset_mgr.delete_preset(preset_id)
            self.rebuild_preset_cards()

    def _on_export_preset(self, preset_id: str) -> None:
        preset = self.controller.preset_mgr.get_preset(preset_id)
        if preset is None:
            return
        safe_filename = preset.name.lower().replace(" ", "_") + ".json"
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Export Preset as JSON"),
            safe_filename,
            tr("JSON Files (*.json)"),
        )
        if path:
            try:
                self.controller.preset_mgr.export_preset_file(preset_id, path)
            except Exception as exc:
                QMessageBox.critical(self, tr("Export Failed"), str(exc))

    def _on_import_preset(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Import Preset JSON"),
            "",
            tr("JSON Files (*.json)"),
        )
        if path:
            try:
                self.controller.preset_mgr.import_preset_file(path)
                self.rebuild_preset_cards()
            except Exception as exc:
                QMessageBox.critical(self, tr("Preset Import Failed"), str(exc))
