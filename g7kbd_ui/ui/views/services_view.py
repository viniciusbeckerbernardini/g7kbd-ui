# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.12 Linux & Systemd OS Integration View."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.controller import AppController
from g7kbd_ui.models.device import DiagnosticReport, ServiceUnitStatus
from g7kbd_ui.models.effects import dim_to_brightness


class ServicesView(QWidget):
    """Displays status and PolicyKit actions for systemd units, udev rules, and Fn+F10 integration."""

    request_service_action = pyqtSignal(str, str)  # (unit_name, action)
    request_reload_udev = pyqtSignal()
    request_refresh = pyqtSignal()
    request_open_brightness = pyqtSignal()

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

        # Top header card
        top_card = QFrame()
        top_card.setObjectName("Card")
        t_lay = QHBoxLayout(top_card)
        t_lay.setContentsMargins(16, 12, 16, 12)

        txt_col = QVBoxLayout()
        lbl_t = QLabel("Serviços systemd e Integração com o Linux")
        lbl_t.setObjectName("CardTitle")
        txt_col.addWidget(lbl_t)
        lbl_sub = QLabel(
            "Consulte o estado em tempo real dos serviços instalados pelo g7kbd. "
            "Ações administrativas utilizam PolicyKit (pkexec), sem executar a interface gráfica como root."
        )
        lbl_sub.setObjectName("MutedLabel")
        lbl_sub.setWordWrap(True)
        txt_col.addWidget(lbl_sub)
        t_lay.addLayout(txt_col, 1)

        btn_ref = QPushButton("Atualizar Estado")
        btn_ref.clicked.connect(self.request_refresh.emit)
        t_lay.addWidget(btn_ref)
        root.addWidget(top_card)

        # Systemd unit cards container
        self.units_layout = QVBoxLayout()
        self.units_layout.setSpacing(10)
        root.addLayout(self.units_layout)

        # Linux Integration & Fn+F10 Health Checklist
        os_card = QFrame()
        os_card.setObjectName("Card")
        o_lay = QVBoxLayout(os_card)
        o_lay.setContentsMargins(16, 14, 16, 14)
        o_lay.setSpacing(10)

        lbl_os = QLabel("Componentes do Sistema Operacional e Suporte Fn+F10")
        lbl_os.setObjectName("CardTitle")
        o_lay.addWidget(lbl_os)

        self.os_grid = QGridLayout()
        self.os_grid.setSpacing(8)
        self.lbl_udev = QLabel()
        self.lbl_hwdb = QLabel()
        self.lbl_plugdev = QLabel()
        self.lbl_pkexec = QLabel()
        self.lbl_evdev = QLabel()
        self.lbl_fnf10_levels = QLabel()

        items = [
            ("Regra udev (acesso sem root):", self.lbl_udev),
            ("Mapeamento hwdb (scancode 0x69 → Fn+F10):", self.lbl_hwdb),
            ("Grupo plugdev (sessão atual):", self.lbl_plugdev),
            ("PolicyKit (pkexec):", self.lbl_pkexec),
            ("Teclado interno AT evdev:", self.lbl_evdev),
            ("Ciclo atual do atalho Fn+F10:", self.lbl_fnf10_levels),
        ]
        for row_idx, (caption, val_lbl) in enumerate(items):
            cap = QLabel(caption)
            cap.setObjectName("MutedLabel")
            self.os_grid.addWidget(cap, row_idx, 0)
            val_lbl.setWordWrap(True)
            self.os_grid.addWidget(val_lbl, row_idx, 1)
        o_lay.addLayout(self.os_grid)

        act_row = QHBoxLayout()
        btn_udev = QPushButton("Recarregar Regras udev (PolicyKit)")
        btn_udev.clicked.connect(self.request_reload_udev.emit)
        act_row.addWidget(btn_udev)

        btn_edit_hk = QPushButton("Configurar Níveis do Fn+F10…")
        btn_edit_hk.clicked.connect(self.request_open_brightness.emit)
        act_row.addWidget(btn_edit_hk)
        act_row.addStretch()
        o_lay.addLayout(act_row)

        root.addWidget(os_card)
        root.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def refresh_view(self, report: DiagnosticReport) -> None:
        while self.units_layout.count():
            item = self.units_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        units = self.controller.systemd_mgr.query_all_units()
        for u in units:
            self.units_layout.addWidget(self._build_unit_card(u, report.pkexec_available))

        self.lbl_udev.setText(
            "✔ Instalada (60-dellg7-keyboard-lights.rules)"
            if report.udev_rule_installed
            else "✕ Ausente — execute 'sudo ./install.sh' ou instale o pacote .deb"
        )
        self.lbl_hwdb.setText(
            "✔ Instalado (61-g7kbd-hotkey.hwdb)"
            if report.hwdb_rule_installed
            else "✕ Ausente (necessário para tecla Fn+F10)"
        )
        self.lbl_plugdev.setText(
            "✔ Usuário pertence ao grupo plugdev"
            if report.user_in_plugdev
            else "ℹ Não pertence ao plugdev (normal em sessão gráfica local com systemd-logind uaccess)"
        )
        self.lbl_pkexec.setText(
            "✔ Disponível" if report.pkexec_available else "✕ Não encontrado no PATH"
        )
        self.lbl_evdev.setText(
            f"✔ Detectado em {report.internal_kbd_event_node}"
            if report.internal_kbd_event_node
            else "ℹ Não detectado neste host (/proc/bus/input/devices)"
        )

        cycle_txt = " → ".join(
            f"{dim_to_brightness(d)}% (dim {d})" for d in report.hotkey_dim_levels
        )
        self.lbl_fnf10_levels.setText(cycle_txt)

    def _build_unit_card(self, unit: ServiceUnitStatus, pkexec_ok: bool) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)

        top = QHBoxLayout()
        dot = "●" if unit.is_active else "○"
        color = "#2ECC71" if unit.is_active else ("#9AA6B8" if unit.installed else "#E74C3C")
        lbl_name = QLabel(f'<span style="color:{color}">{dot}</span>  {unit.name}')
        lbl_name.setObjectName("CardTitle")
        top.addWidget(lbl_name)
        top.addStretch()

        badge_txt = (
            f"Estado: {unit.active_state} ({unit.sub_state})  |  Boot: {unit.unit_file_state}"
            if unit.installed
            else "Não instalado neste sistema"
        )
        lbl_state = QLabel(badge_txt)
        lbl_state.setObjectName("CodePill")
        top.addWidget(lbl_state)
        lay.addLayout(top)

        lbl_desc = QLabel(unit.description)
        lbl_desc.setObjectName("MutedLabel")
        lbl_desc.setWordWrap(True)
        lay.addWidget(lbl_desc)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        actions = [
            ("Iniciar", "start"),
            ("Reiniciar", "restart"),
            ("Parar", "stop"),
            ("Ativar no Boot", "enable"),
            ("Desativar", "disable"),
        ]
        for label, act in actions:
            btn = QPushButton(label)
            btn.setEnabled(pkexec_ok and unit.installed)
            btn.clicked.connect(
                lambda _c=False, u=unit.name, a=act: self.request_service_action.emit(u, a)
            )
            btn_row.addWidget(btn)
        lay.addLayout(btn_row)
        return card
