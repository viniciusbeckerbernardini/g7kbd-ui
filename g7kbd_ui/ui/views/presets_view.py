# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.8 Presets View: Save, apply, edit, delete, import, and export custom & built-in presets."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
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
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.controller import AppController
from g7kbd_ui.core.presets_manager import Preset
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
        lbl_title = QLabel("Salvar Configuração Atual como Preset")
        lbl_title.setObjectName("CardTitle")
        h_row.addWidget(lbl_title)
        h_row.addStretch()

        lbl_path = QLabel(f"Arquivo local: {self.controller.preset_mgr.storage_path}")
        lbl_path.setObjectName("MutedLabel")
        h_row.addWidget(lbl_path)
        s_lay.addLayout(h_row)

        form_row = QHBoxLayout()
        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText("Nome do preset (ex.: Meu Setup Noturno)")
        form_row.addWidget(self.edit_name, 2)

        self.edit_desc = QLineEdit()
        self.edit_desc.setPlaceholderText("Descrição opcional")
        form_row.addWidget(self.edit_desc, 3)

        self.chk_include_bright = QCheckBox("Salvar brilho")
        self.chk_include_bright.setChecked(True)
        form_row.addWidget(self.chk_include_bright)

        btn_save = QPushButton("+ Salvar Preset")
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._on_save_new_preset)
        form_row.addWidget(btn_save)

        btn_import = QPushButton("Importar JSON…")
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
        badge = "Integrado" if preset.builtin else "Personalizado"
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
            f" • Brilho: {preset.config.brightness_percent}%"
            if preset.config.brightness_percent is not None
            else ""
        )
        lbl_sum = QLabel(f"Resumo: {preset.config.summary_label()}{b_txt}")
        lbl_sum.setObjectName("MutedLabel")
        info_row.addWidget(lbl_sum)
        info_row.addStretch()

        btn_load = QPushButton("Carregar no Editor")
        btn_load.clicked.connect(lambda _c=False, pid=preset.id: self._on_load_into_editor(pid))
        info_row.addWidget(btn_load)

        btn_export = QPushButton("Exportar")
        btn_export.clicked.connect(lambda _c=False, pid=preset.id: self._on_export_preset(pid))
        info_row.addWidget(btn_export)

        if not preset.builtin:
            btn_overwrite = QPushButton("Sobrescrever com Atual")
            btn_overwrite.setToolTip("Atualiza este preset com a configuração atualmente no visualizador")
            btn_overwrite.clicked.connect(
                lambda _c=False, pid=preset.id: self._on_overwrite_preset(pid)
            )
            info_row.addWidget(btn_overwrite)

            btn_rename = QPushButton("Renomear")
            btn_rename.clicked.connect(lambda _c=False, pid=preset.id: self._on_rename_preset(pid))
            info_row.addWidget(btn_rename)

            btn_del = QPushButton("Excluir")
            btn_del.setObjectName("DangerButton")
            btn_del.clicked.connect(lambda _c=False, pid=preset.id: self._on_delete_preset(pid))
            info_row.addWidget(btn_del)

        btn_apply = QPushButton("Aplicar Preset")
        btn_apply.setObjectName("PrimaryButton")
        btn_apply.clicked.connect(lambda _c=False, pid=preset.id: self.request_apply_preset.emit(pid))
        info_row.addWidget(btn_apply)

        lay.addLayout(info_row)
        return card

    def _on_save_new_preset(self) -> None:
        name = self.edit_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Nome Obrigatório", "Digite um nome para salvar o preset.")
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
            QMessageBox.critical(self, "Erro ao Salvar Preset", str(exc))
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
            "Atualizar Preset",
            f"Deseja atualizar o preset '{preset.name}' com a configuração atual do visualizador?",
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
            self, "Renomear Preset", "Novo nome do preset:", text=preset.name
        )
        if ok and new_name.strip():
            new_desc, ok2 = QInputDialog.getText(
                self, "Descrição do Preset", "Descrição:", text=preset.description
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
            "Excluir Preset",
            f"Tem certeza que deseja excluir o preset '{preset.name}'?",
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
            "Exportar Preset como JSON",
            safe_filename,
            "Arquivos JSON (*.json)",
        )
        if path:
            try:
                self.controller.preset_mgr.export_preset_file(preset_id, path)
            except Exception as exc:
                QMessageBox.critical(self, "Falha ao Exportar", str(exc))

    def _on_import_preset(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Preset JSON",
            "",
            "Arquivos JSON (*.json)",
        )
        if path:
            try:
                self.controller.preset_mgr.import_preset_file(path)
                self.rebuild_preset_cards()
            except Exception as exc:
                QMessageBox.critical(self, "Falha ao Importar Preset", str(exc))
