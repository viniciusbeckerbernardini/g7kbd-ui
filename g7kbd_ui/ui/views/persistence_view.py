# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.9 Persistence & 5.10 Power State Flash Slots View."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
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
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.i18n import tr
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
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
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
        lbl_v = QLabel(tr("1. Temporary Configuration (Volatile — Slot 0xFFFF)"))
        lbl_v.setObjectName("CardTitle")
        v_top.addWidget(lbl_v)
        v_top.addStretch()

        btn_vol = QPushButton(tr("Apply Temporarily Now"))
        btn_vol.setObjectName("PrimaryButton")
        btn_vol.clicked.connect(self.request_apply_volatile.emit)
        v_top.addWidget(btn_vol)
        v_lay.addLayout(v_top)

        lbl_v_desc = QLabel(
            tr(
                "Applies the current configuration immediately without administrator password and with zero flash wear. Ideal for testing and daily tweaks; resets after reboot/suspend unless systemd persistence is enabled."
            )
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
        lbl_s = QLabel(tr("2. systemd Persistence (/etc/g7kbd.conf — Recommended)"))
        lbl_s.setObjectName("CardTitle")
        s_top.addWidget(lbl_s)
        s_top.addStretch()

        self.lbl_conf_state = QLabel("")
        self.lbl_conf_state.setObjectName("MutedLabel")
        s_top.addWidget(self.lbl_conf_state)
        s_lay.addLayout(s_top)

        lbl_s_desc = QLabel(
            tr(
                "Writes arguments to /etc/g7kbd.conf for automatic application at boot (g7kbd.service) and after suspend (g7kbd-resume.service), with zero controller flash wear. Prompts for PolicyKit (pkexec) authentication."
            )
        )
        lbl_s_desc.setObjectName("MutedLabel")
        lbl_s_desc.setWordWrap(True)
        s_lay.addWidget(lbl_s_desc)

        cur_row = QHBoxLayout()
        lbl_cur = QLabel(tr("Current /etc/g7kbd.conf:"))
        lbl_cur.setObjectName("MutedLabel")
        cur_row.addWidget(lbl_cur)

        self.lbl_current_conf = QLabel(tr("Not found"))
        self.lbl_current_conf.setObjectName("CodePill")
        self.lbl_current_conf.setWordWrap(True)
        self.lbl_current_conf.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        cur_row.addWidget(self.lbl_current_conf, 1)

        btn_load_conf = QPushButton(tr("Load into Visualizer"))
        btn_load_conf.clicked.connect(self._on_load_from_conf)
        cur_row.addWidget(btn_load_conf)
        s_lay.addLayout(cur_row)

        edit_row = QHBoxLayout()
        lbl_new_args = QLabel(tr("New ARGS to write:"))
        lbl_new_args.setObjectName("MutedLabel")
        edit_row.addWidget(lbl_new_args)

        self.edit_systemd_args = QLineEdit()
        edit_row.addWidget(self.edit_systemd_args, 1)

        btn_sync_editor = QPushButton(tr("Use Current Screen Config"))
        btn_sync_editor.clicked.connect(self.sync_from_working_config)
        edit_row.addWidget(btn_sync_editor)
        s_lay.addLayout(edit_row)

        act_sys_row = QHBoxLayout()
        self.chk_restart_svc = QCheckBox(tr("Restart g7kbd.service immediately after saving"))
        self.chk_restart_svc.setChecked(True)
        act_sys_row.addWidget(self.chk_restart_svc)
        act_sys_row.addStretch()

        btn_save_sys = QPushButton(tr("Save to /etc/g7kbd.conf (PolicyKit)"))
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

        lbl_f = QLabel(tr("3. Controller Flash Persistence (--save)"))
        lbl_f.setObjectName("CardTitle")
        f_lay.addWidget(lbl_f)

        warn_box = QFrame()
        warn_box.setObjectName("BannerWarning")
        wb_lay = QVBoxLayout(warn_box)
        wb_lay.setContentsMargins(12, 8, 12, 8)
        lbl_w = QLabel(
            tr(
                "Flash Wear Warning: writes to internal USB controller slots (AC Charged, AC Charging, and DC On, plus LEDs off in Sleep slots). Works in BIOS and without OS services, but controller flash has finite write cycles. Never executed automatically."
            )
        )
        lbl_w.setWordWrap(True)
        wb_lay.addWidget(lbl_w)
        f_lay.addWidget(warn_box)

        f_row = QHBoxLayout()
        self.lbl_flash_preview = QLabel("g7kbd set --save ...")
        self.lbl_flash_preview.setObjectName("CodePill")
        self.lbl_flash_preview.setWordWrap(True)
        self.lbl_flash_preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        f_row.addWidget(self.lbl_flash_preview, 1)

        btn_flash_save = QPushButton(tr("Write Default to Flash (--save)…"))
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

        lbl_sl = QLabel(tr("4. Advanced: Individual Power-State Flash Slots (--slot)"))
        lbl_sl.setObjectName("CardTitle")
        sl_lay.addWidget(lbl_sl)

        lbl_sl_desc = QLabel(
            tr(
                "Individually program autonomous keyboard behavior for each laptop power state (for example, set 'DC Low 0x60' to pulse red on low battery). Uses the lighting configuration currently shown in the visualizer above."
            )
        )
        lbl_sl_desc.setObjectName("MutedLabel")
        lbl_sl_desc.setWordWrap(True)
        sl_lay.addWidget(lbl_sl_desc)

        sl_row = QHBoxLayout()
        lbl_pick = QLabel(tr("Power slot:"))
        sl_row.addWidget(lbl_pick)

        self.combo_slot = QComboBox()
        for slot in POWER_SLOTS:
            self.combo_slot.addItem(f"{slot.label} ({slot.hex_code})", userData=slot.slot_id)
        self.combo_slot.currentIndexChanged.connect(self._update_slot_info)
        sl_row.addWidget(self.combo_slot)

        self.lbl_slot_meaning = QLabel("")
        self.lbl_slot_meaning.setObjectName("MutedLabel")
        self.lbl_slot_meaning.setWordWrap(True)
        sl_row.addWidget(self.lbl_slot_meaning, 1)
        sl_lay.addLayout(sl_row)

        sl_cmd_row = QHBoxLayout()
        self.lbl_slot_preview = QLabel("")
        self.lbl_slot_preview.setObjectName("CodePill")
        self.lbl_slot_preview.setWordWrap(True)
        self.lbl_slot_preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        sl_cmd_row.addWidget(self.lbl_slot_preview, 1)

        btn_write_slot = QPushButton(tr("Write to This Slot (--slot)…"))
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
            tr("/etc/g7kbd.conf file present") if exists else tr("/etc/g7kbd.conf not created yet")
        )
        self.lbl_current_conf.setText(f'ARGS="{args}"' if args is not None else tr("(not set)"))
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
            self.lbl_flash_preview.setText(tr("Invalid configuration: {err}", err=exc))

    def _update_slot_info(self) -> None:
        idx = self.combo_slot.currentIndex()
        if not (0 <= idx < len(POWER_SLOTS)):
            return
        slot_def = POWER_SLOTS[idx]
        self.lbl_slot_meaning.setText(slot_def.description)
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
            QMessageBox.critical(self, tr("Error Reading /etc/g7kbd.conf"), str(exc))
            return
        if cfg is None:
            QMessageBox.information(
                self,
                tr("/etc/g7kbd.conf Unavailable"),
                tr("No valid ARGS entry found in /etc/g7kbd.conf."),
            )
            return
        self.controller.working_config = cfg
        self.sync_from_working_config()
        self.config_loaded_from_systemd.emit()

    def _on_save_systemd(self) -> None:
        args_txt = self.edit_systemd_args.text().strip()
        if not args_txt:
            QMessageBox.warning(
                self,
                tr("Empty ARGS"),
                tr("Enter the arguments to save into /etc/g7kbd.conf."),
            )
            return
        self.request_save_systemd.emit(args_txt, self.chk_restart_svc.isChecked())

    def _on_confirm_flash_save(self) -> None:
        dlg = FlashWarningDialog(
            operation_title=tr("Write full power-on default to flash (--save)"),
            command_preview=self.lbl_flash_preview.text(),
            slot_description=tr(
                "Updates AC Charged (0x5C), AC Charging (0x5D), DC On (0x5F), and sets LEDs off for AC Sleep (0x5B) and DC Sleep (0x5E)."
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
            operation_title=tr(
                "Write individual slot {label} ({hex_code})",
                label=slot_def.label,
                hex_code=slot_def.hex_code,
            ),
            command_preview=self.lbl_slot_preview.text(),
            slot_description=tr("Target power state: {desc}", desc=slot_def.description),
            parent=self,
        )
        if dlg.exec() == FlashWarningDialog.DialogCode.Accepted:
            self.request_flash_slot.emit(slot_def.slot_id)
