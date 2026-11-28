# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.9 Persistence & 5.10 Power State Flash Slots View."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.models.constants import POWER_SLOTS
from g7kbd_ui.ui.widgets.flash_warning_dialog import FlashWarningDialog


class PersistenceView(QWidget):
    """Covers Volatile, Systemd (/etc/g7kbd.conf), Flash (--save), and Individual Power Slots (--slot)."""

    request_apply_volatile = pyqtSignal()
    request_save_systemd = pyqtSignal(str, bool)  # (args_str, restart_service)
    request_flash_save = pyqtSignal()
    request_flash_slot = pyqtSignal(int)  # slot_id
    config_loaded_from_systemd = pyqtSignal()

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(4, 4, 8, 12)
        root.setSpacing(14)

        # Level 1: Temporary / Volatile
        vol_card = QFrame()
        vol_card.setObjectName("Card")
        v_lay = QVBoxLayout(vol_card)
        v_lay.setContentsMargins(16, 12, 16, 12)
        v_lay.setSpacing(6)

        v_top = QHBoxLayout()
        lbl_v = QLabel("1. Configuração Temporária (Volátil — Slot 0xFFFF)")
        lbl_v.setObjectName("CardTitle")
        v_top.addWidget(lbl_v)
        v_top.addStretch()

        btn_vol = QPushButton("Aplicar Temporariamente Agora")
        btn_vol.setObjectName("PrimaryButton")
        btn_vol.clicked.connect(self.request_apply_volatile.emit)
        v_top.addWidget(btn_vol)
        v_lay.addLayout(v_top)

        lbl_v_desc = QLabel(
            "Aplica imediatamente a configuração atual sem exigir senha administrativa e sem desgaste de memória flash. "
            "Ideal para testes e uso diário; é desfeita após reinicialização ou suspensão caso o serviço systemd não esteja configurado."
        )
        lbl_v_desc.setObjectName("MutedLabel")
        lbl_v_desc.setWordWrap(True)
        v_lay.addWidget(lbl_v_desc)
        root.addWidget(vol_card)

        # Level 2: Systemd Persistence (/etc/g7kbd.conf)
        sys_card = QFrame()
        sys_card.setObjectName("Card")
        s_lay = QVBoxLayout(sys_card)
        s_lay.setContentsMargins(16, 14, 16, 14)
        s_lay.setSpacing(8)

        s_top = QHBoxLayout()
        lbl_s = QLabel("2. Persistência via systemd (/etc/g7kbd.conf — Recomendado)")
        lbl_s.setObjectName("CardTitle")
        s_top.addWidget(lbl_s)
        s_top.addStretch()

        self.lbl_conf_state = QLabel("")
        self.lbl_conf_state.setObjectName("MutedLabel")
        s_top.addWidget(self.lbl_conf_state)
        s_lay.addLayout(s_top)

        lbl_s_desc = QLabel(
            "Grava os argumentos em /etc/g7kbd.conf para aplicação automática no boot (g7kbd.service) "
            "e ao retornar da suspensão (g7kbd-resume.service), com zero desgaste da memória flash do hardware. "
            "Solicita autenticação via PolicyKit (pkexec)."
        )
        lbl_s_desc.setObjectName("MutedLabel")
        lbl_s_desc.setWordWrap(True)
        s_lay.addWidget(lbl_s_desc)

        cur_row = QHBoxLayout()
        lbl_cur = QLabel("Configuração atual em /etc/g7kbd.conf:")
        lbl_cur.setObjectName("MutedLabel")
        cur_row.addWidget(lbl_cur)

        self.lbl_current_conf = QLabel("Não encontrado")
        self.lbl_current_conf.setObjectName("CodePill")
        cur_row.addWidget(self.lbl_current_conf, 1)

        btn_load_conf = QPushButton("Carregar no Visualizador")
        btn_load_conf.clicked.connect(self._on_load_from_conf)
        cur_row.addWidget(btn_load_conf)
        s_lay.addLayout(cur_row)

        edit_row = QHBoxLayout()
        lbl_new_args = QLabel("Novo ARGS a gravar:")
        lbl_new_args.setObjectName("MutedLabel")
        edit_row.addWidget(lbl_new_args)

        self.edit_systemd_args = QLineEdit()
        edit_row.addWidget(self.edit_systemd_args, 1)

        btn_sync_editor = QPushButton("Usar Config Atual da Tela")
        btn_sync_editor.clicked.connect(self.sync_from_working_config)
        edit_row.addWidget(btn_sync_editor)
        s_lay.addLayout(edit_row)

        act_sys_row = QHBoxLayout()
        self.chk_restart_svc = QCheckBox("Reiniciar g7kbd.service imediatamente após salvar")
        self.chk_restart_svc.setChecked(True)
        act_sys_row.addWidget(self.chk_restart_svc)
        act_sys_row.addStretch()

        btn_save_sys = QPushButton("Salvar em /etc/g7kbd.conf (PolicyKit)")
        btn_save_sys.setObjectName("PrimaryButton")
        btn_save_sys.clicked.connect(self._on_save_systemd)
        act_sys_row.addWidget(btn_save_sys)
        s_lay.addLayout(act_sys_row)
        root.addWidget(sys_card)

        # Level 3: Hardware Flash Persistence (--save)
        flash_card = QFrame()
        flash_card.setObjectName("Card")
        f_lay = QVBoxLayout(flash_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_lay.setSpacing(8)

        lbl_f = QLabel("3. Persistência na Memória Flash do Controlador (--save)")
        lbl_f.setObjectName("CardTitle")
        f_lay.addWidget(lbl_f)

        warn_box = QFrame()
        warn_box.setObjectName("BannerWarning")
        wb_lay = QVBoxLayout(warn_box)
        wb_lay.setContentsMargins(12, 8, 12, 8)
        lbl_w = QLabel(
            "Aviso de Vida Útil da Flash: grava nos slots internos do controlador USB (AC Charged, AC Charging e DC On, "
            "além de desligar nos slots Sleep). Funciona na BIOS e sem software instalado, porém a memória flash do "
            "controlador possui ciclos limitados de escrita. Nunca executado automaticamente."
        )
        lbl_w.setWordWrap(True)
        wb_lay.addWidget(lbl_w)
        f_lay.addWidget(warn_box)

        f_row = QHBoxLayout()
        self.lbl_flash_preview = QLabel("g7kbd set --save ...")
        self.lbl_flash_preview.setObjectName("CodePill")
        self.lbl_flash_preview.setWordWrap(True)
        f_row.addWidget(self.lbl_flash_preview, 1)

        btn_flash_save = QPushButton("Gravar Padrão na Flash (--save)…")
        btn_flash_save.setObjectName("DangerButton")
        btn_flash_save.clicked.connect(self._on_confirm_flash_save)
        f_row.addWidget(btn_flash_save)
        f_lay.addLayout(f_row)
        root.addWidget(flash_card)

        # Section 5.10: Individual Power Slots (--slot 0x5B..0x61)
        slot_card = QFrame()
        slot_card.setObjectName("Card")
        sl_lay = QVBoxLayout(slot_card)
        sl_lay.setContentsMargins(16, 14, 16, 14)
        sl_lay.setSpacing(8)

        lbl_sl = QLabel("4. Avançado: Slots Individuais de Energia na Flash (--slot)")
        lbl_sl.setObjectName("CardTitle")
        sl_lay.addWidget(lbl_sl)

        lbl_sl_desc = QLabel(
            "Programe individualmente o comportamento autônomo do teclado em cada estado de energia do notebook "
            "(por exemplo, configurar o slot 'DC Low 0x60' para pulsar vermelho quando a bateria estiver fraca). "
            "Utiliza o efeito atualmente configurado no visualizador acima."
        )
        lbl_sl_desc.setObjectName("MutedLabel")
        lbl_sl_desc.setWordWrap(True)
        sl_lay.addWidget(lbl_sl_desc)

        sl_row = QHBoxLayout()
        lbl_pick = QLabel("Slot de energia:")
        sl_row.addWidget(lbl_pick)

        self.combo_slot = QComboBox()
        for slot in POWER_SLOTS:
            self.combo_slot.addItem(f"{slot.label_pt} ({slot.hex_code})", userData=slot.slot_id)
        self.combo_slot.currentIndexChanged.connect(self._update_slot_info)
        sl_row.addWidget(self.combo_slot)

        self.lbl_slot_meaning = QLabel("")
        self.lbl_slot_meaning.setObjectName("MutedLabel")
        sl_row.addWidget(self.lbl_slot_meaning, 1)
        sl_lay.addLayout(sl_row)

        sl_cmd_row = QHBoxLayout()
        self.lbl_slot_preview = QLabel("")
        self.lbl_slot_preview.setObjectName("CodePill")
        self.lbl_slot_preview.setWordWrap(True)
        sl_cmd_row.addWidget(self.lbl_slot_preview, 1)

        btn_write_slot = QPushButton("Gravar neste Slot (--slot)…")
        btn_write_slot.setObjectName("DangerButton")
        btn_write_slot.clicked.connect(self._on_confirm_slot_write)
        sl_cmd_row.addWidget(btn_write_slot)
        sl_lay.addLayout(sl_cmd_row)

        root.addWidget(slot_card)
        root.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.refresh_state()

    def refresh_state(self) -> None:
        exists = self.controller.persistence_mgr.conf_exists()
        args = self.controller.persistence_mgr.read_systemd_args()
        self.lbl_conf_state.setText(
            "Arquivo /etc/g7kbd.conf presente" if exists else "/etc/g7kbd.conf ainda não criado"
        )
        self.lbl_current_conf.setText(f'ARGS="{args}"' if args is not None else "(não definido)")
        self.sync_from_working_config()

    def sync_from_working_config(self) -> None:
        try:
            conf_args = CommandBuilder.format_systemd_conf_args(
                self.controller.working_config,
                total_zones=self.controller.zone_mgr.zone_count,
            )
            self.edit_systemd_args.setText(conf_args)

            save_argv = CommandBuilder.build_set_args(
                self.controller.working_config,
                total_zones=self.controller.zone_mgr.zone_count,
                save=True,
            )
            self.lbl_flash_preview.setText("g7kbd " + " ".join(save_argv))
            self._update_slot_info()
        except ValueError as exc:
            self.lbl_flash_preview.setText(f"Configuração inválida: {exc}")

    def _update_slot_info(self) -> None:
        idx = self.combo_slot.currentIndex()
        if not (0 <= idx < len(POWER_SLOTS)):
            return
        slot_def = POWER_SLOTS[idx]
        self.lbl_slot_meaning.setText(slot_def.description_pt)
        try:
            slot_argv = CommandBuilder.build_set_args(
                self.controller.working_config,
                total_zones=self.controller.zone_mgr.zone_count,
                slot=slot_def.slot_id,
            )
            self.lbl_slot_preview.setText("g7kbd " + " ".join(slot_argv))
        except ValueError as exc:
            self.lbl_slot_preview.setText(str(exc))

    def _on_load_from_conf(self) -> None:
        try:
            cfg = self.controller.persistence_mgr.load_systemd_config_model(
                total_zones=self.controller.zone_mgr.zone_count
            )
        except ValueError as exc:
            QMessageBox.critical(self, "Erro ao Ler /etc/g7kbd.conf", str(exc))
            return
        if cfg is None:
            QMessageBox.information(
                self,
                "/etc/g7kbd.conf Indisponível",
                "Nenhum argumento ARGS válido encontrado em /etc/g7kbd.conf.",
            )
            return
        self.controller.working_config = cfg
        self.sync_from_working_config()
        self.config_loaded_from_systemd.emit()

    def _on_save_systemd(self) -> None:
        args_txt = self.edit_systemd_args.text().strip()
        if not args_txt:
            QMessageBox.warning(self, "ARGS Vazio", "Informe os argumentos a salvar em /etc/g7kbd.conf.")
            return
        self.request_save_systemd.emit(args_txt, self.chk_restart_svc.isChecked())

    def _on_confirm_flash_save(self) -> None:
        dlg = FlashWarningDialog(
            operation_title="Gravar padrão completo na memória flash (--save)",
            command_preview=self.lbl_flash_preview.text(),
            slot_description=(
                "Atualiza os slots AC Charged (0x5C), AC Charging (0x5D), DC On (0x5F) "
                "e define LEDs desligados em AC Sleep (0x5B) e DC Sleep (0x5E)."
            ),
            parent=self,
        )
        if dlg.exec() == FlashWarningDialog.DialogCode.Accepted:
            self.request_flash_save.emit()

    def _on_confirm_slot_write(self) -> None:
        idx = self.combo_slot.currentIndex()
        if not (0 <= idx < len(POWER_SLOTS)):
            return
        slot_def = POWER_SLOTS[idx]
        dlg = FlashWarningDialog(
            operation_title=f"Gravar slot individual {slot_def.label_pt} ({slot_def.hex_code})",
            command_preview=self.lbl_slot_preview.text(),
            slot_description=f"Estado de energia alvo: {slot_def.description_pt}",
            parent=self,
        )
        if dlg.exec() == FlashWarningDialog.DialogCode.Accepted:
            self.request_flash_slot.emit(slot_def.slot_id)
