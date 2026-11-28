# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.1 Dashboard View: Connection status, hardware telemetry, quick effects, and quick brightness."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.controller import AppController
from g7kbd_ui.models.device import ConnectionState, DiagnosticReport
from g7kbd_ui.models.effects import brightness_to_dim


class _MetricTile(QFrame):
    def __init__(self, label: str, value: str = "—", subtext: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SubCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(3)

        self.lbl_caption = QLabel(label)
        self.lbl_caption.setObjectName("MutedLabel")
        lay.addWidget(self.lbl_caption)

        self.lbl_val = QLabel(value)
        self.lbl_val.setObjectName("MetricValue")
        self.lbl_val.setWordWrap(True)
        lay.addWidget(self.lbl_val)

        self.lbl_sub = QLabel(subtext)
        self.lbl_sub.setObjectName("MutedLabel")
        self.lbl_sub.setWordWrap(True)
        lay.addWidget(self.lbl_sub)
        if not subtext:
            self.lbl_sub.hide()

    def set_metric(self, value: str, subtext: str = "") -> None:
        self.lbl_val.setText(value)
        self.lbl_sub.setText(subtext)
        self.lbl_sub.setVisible(bool(subtext))


class DashboardView(QWidget):
    """Initial overview screen showing controller health, telemetry, and rapid controls."""

    request_quick_effect = pyqtSignal(str, list)  # (effect_name, colors_list)
    request_brightness = pyqtSignal(int)
    request_refresh = pyqtSignal()
    request_navigate = pyqtSignal(str)  # page key
    request_enable_mock = pyqtSignal()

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

        # Connection Status Banner
        self.banner = QFrame()
        self.banner.setObjectName("BannerError")
        b_lay = QVBoxLayout(self.banner)
        b_lay.setContentsMargins(16, 14, 16, 14)
        b_lay.setSpacing(8)

        b_top = QHBoxLayout()
        self.lbl_conn_title = QLabel("Verificando controlador RGB…")
        self.lbl_conn_title.setObjectName("CardTitle")
        b_top.addWidget(self.lbl_conn_title)
        b_top.addStretch()

        btn_refresh = QPushButton("Atualizar Status")
        btn_refresh.clicked.connect(self.request_refresh.emit)
        b_top.addWidget(btn_refresh)

        self.btn_diag = QPushButton("Abrir Diagnóstico")
        self.btn_diag.clicked.connect(lambda: self.request_navigate.emit("diagnostics"))
        b_top.addWidget(self.btn_diag)

        self.btn_mock = QPushButton("Testar em Modo Simulação")
        self.btn_mock.setToolTip(
            "Ativa o modo de desenvolvimento (--dry-run) para testar a interface sem hardware conectado"
        )
        self.btn_mock.clicked.connect(self.request_enable_mock.emit)
        b_top.addWidget(self.btn_mock)

        b_lay.addLayout(b_top)

        self.lbl_conn_desc = QLabel("")
        self.lbl_conn_desc.setWordWrap(True)
        b_lay.addWidget(self.lbl_conn_desc)

        self.lbl_hints = QLabel("")
        self.lbl_hints.setObjectName("MutedLabel")
        self.lbl_hints.setWordWrap(True)
        b_lay.addWidget(self.lbl_hints)
        root.addWidget(self.banner)

        # Hardware Telemetry Grid
        telemetry_card = QFrame()
        telemetry_card.setObjectName("Card")
        t_lay = QVBoxLayout(telemetry_card)
        t_lay.setContentsMargins(16, 14, 16, 14)
        t_lay.setSpacing(10)

        lbl_tel = QLabel("Identificação e Estado do Dispositivo")
        lbl_tel.setObjectName("CardTitle")
        t_lay.addWidget(lbl_tel)

        grid = QGridLayout()
        grid.setSpacing(10)
        self.tile_device = _MetricTile("Controlador / Nó HID", "Não detectado")
        self.tile_fw = _MetricTile("Versão do Firmware", "—")
        self.tile_platform = _MetricTile("Platform ID", "—")
        self.tile_zones = _MetricTile("Zonas Disponíveis", "—")
        self.tile_brightness = _MetricTile("Brilho Atual", "Não lido")
        self.tile_effect = _MetricTile("Efeito Configurado", "—")

        grid.addWidget(self.tile_device, 0, 0)
        grid.addWidget(self.tile_fw, 0, 1)
        grid.addWidget(self.tile_platform, 0, 2)
        grid.addWidget(self.tile_zones, 1, 0)
        grid.addWidget(self.tile_brightness, 1, 1)
        grid.addWidget(self.tile_effect, 1, 2)
        t_lay.addLayout(grid)
        root.addWidget(telemetry_card)

        # Quick Effects Card + Quick Brightness Card side-by-side
        row_cards = QHBoxLayout()
        row_cards.setSpacing(14)

        quick_fx_card = QFrame()
        quick_fx_card.setObjectName("Card")
        qfx_lay = QVBoxLayout(quick_fx_card)
        qfx_lay.setContentsMargins(16, 14, 16, 14)
        qfx_lay.setSpacing(10)

        lbl_qfx = QLabel("Atalhos Rápidos de Efeitos")
        lbl_qfx.setObjectName("CardTitle")
        qfx_lay.addWidget(lbl_qfx)

        fx_grid = QGridLayout()
        fx_grid.setSpacing(8)
        shortcuts = [
            ("Onda Arco-Íris", "rainbow", [], "#3DAEE9"),
            ("Espectro", "spectrum", [], "#9B59B6"),
            ("Dell Ice Blue", "color", ["00BFFF"], "#00BFFF"),
            ("Vermelho Gamer", "color", ["FF0000"], "#E74C3C"),
            ("Branco Puro", "color", ["FFFFFF"], "#BDC3C7"),
            ("Pulso Ciano", "pulse", ["00FFFF"], "#00CEC9"),
            ("Respiração Roxo", "breathe", ["800080"], "#8E44AD"),
            ("Desligar Tudo", "off", [], "#576574"),
        ]
        for idx, (label, eff, colors, dot_hex) in enumerate(shortcuts):
            btn = QPushButton(f"●  {label}")
            btn.setStyleSheet(f"QPushButton {{ text-align: left; border-left: 3px solid {dot_hex}; }}")
            btn.clicked.connect(
                lambda _c=False, e=eff, cols=colors: self.request_quick_effect.emit(e, cols)
            )
            fx_grid.addWidget(btn, idx // 2, idx % 2)
        qfx_lay.addLayout(fx_grid)
        row_cards.addWidget(quick_fx_card, 3)

        # Quick Brightness & Power Card
        quick_dim_card = QFrame()
        quick_dim_card.setObjectName("Card")
        qd_lay = QVBoxLayout(quick_dim_card)
        qd_lay.setContentsMargins(16, 14, 16, 14)
        qd_lay.setSpacing(10)

        lbl_qd = QLabel("Energia e Brilho Rápido")
        lbl_qd.setObjectName("CardTitle")
        qd_lay.addWidget(lbl_qd)

        power_row = QHBoxLayout()
        btn_on = QPushButton("Ligar (100%)")
        btn_on.setObjectName("PrimaryButton")
        btn_on.clicked.connect(lambda: self._apply_quick_brightness(100))
        power_row.addWidget(btn_on)

        btn_half = QPushButton("Médio (50%)")
        btn_half.clicked.connect(lambda: self._apply_quick_brightness(50))
        power_row.addWidget(btn_half)

        btn_off = QPushButton("Apagar (0%)")
        btn_off.clicked.connect(lambda: self._apply_quick_brightness(0))
        power_row.addWidget(btn_off)
        qd_lay.addLayout(power_row)

        s_header = QHBoxLayout()
        self.lbl_slider_val = QLabel("Brilho: 100% (dim 0)")
        self.lbl_slider_val.setObjectName("MutedLabel")
        s_header.addWidget(self.lbl_slider_val)
        s_header.addStretch()
        qd_lay.addLayout(s_header)

        self.slider_bright = QSlider(Qt.Orientation.Horizontal)
        self.slider_bright.setRange(0, 100)
        self.slider_bright.setValue(100)
        self.slider_bright.valueChanged.connect(
            lambda v: self.lbl_slider_val.setText(f"Brilho: {v}% (g7kbd dim {brightness_to_dim(v)})")
        )
        self.slider_bright.sliderReleased.connect(
            lambda: self.request_brightness.emit(self.slider_bright.value())
        )
        qd_lay.addWidget(self.slider_bright)

        lbl_note = QLabel(
            "Nota técnica: o controlador AW-ELC não reporta leitura de brilho/cor atuais; "
            "os indicadores exibem o último valor aplicado na sessão e o perfil de boot."
        )
        lbl_note.setObjectName("MutedLabel")
        lbl_note.setWordWrap(True)
        qd_lay.addWidget(lbl_note)
        qd_lay.addStretch()
        row_cards.addWidget(quick_dim_card, 2)

        root.addLayout(row_cards)
        root.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def _apply_quick_brightness(self, val: int) -> None:
        self.slider_bright.setValue(val)
        self.request_brightness.emit(val)

    def update_from_report(self, report: DiagnosticReport) -> None:
        state = report.connection_state
        info = report.device_info

        if state == ConnectionState.CONNECTED and info is not None:
            self.banner.setObjectName("BannerConnected")
            self.lbl_conn_title.setText("● Controlador Alienware AW-ELC Conectado")
            self.lbl_conn_desc.setText(
                f"Dispositivo USB 187c:0550/0551 ativo em {info.device_path}. Pronto para aplicar configurações sem privilégios de root."
            )
            self.btn_mock.hide()
        elif state == ConnectionState.MOCK_DEV_MODE:
            self.banner.setObjectName("BannerWarning")
            self.lbl_conn_title.setText("◆ Modo Simulação / Desenvolvimento Ativo (Sem Hardware Físico)")
            self.lbl_conn_desc.setText(
                "A interface está operando sobre 'g7kbd --dry-run -v'. Todos os argumentos e pacotes HID "
                "são gerados e validados pelo g7kbd real, mas nenhum hardware USB está conectado."
            )
            self.btn_mock.hide()
        elif state == ConnectionState.PERMISSION_DENIED:
            self.banner.setObjectName("BannerError")
            self.lbl_conn_title.setText("▲ Permissão Negada ao Acessar o Controlador RGB")
            self.lbl_conn_desc.setText(report.status_message)
            self.btn_mock.show()
        elif state == ConnectionState.CLI_MISSING:
            self.banner.setObjectName("BannerError")
            self.lbl_conn_title.setText("✕ Executável g7kbd Não Encontrado")
            self.lbl_conn_desc.setText(report.status_message)
            self.btn_mock.hide()
        else:
            self.banner.setObjectName("BannerError")
            self.lbl_conn_title.setText("○ Controlador RGB Não Detectado")
            self.lbl_conn_desc.setText(report.status_message)
            self.btn_mock.show()

        # Re-polish banner style after objectName change
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)

        if report.remediation_hints:
            self.lbl_hints.setText("Diagnóstico: " + " • ".join(report.remediation_hints))
            self.lbl_hints.show()
        else:
            self.lbl_hints.hide()

        if info is not None:
            sim_tag = " (Simulado)" if info.is_simulated else ""
            self.tile_device.set_metric(
                f"AW-ELC{sim_tag}",
                f"Nó: {info.device_path} (187c:0550/0551)",
            )
            self.tile_fw.set_metric(info.firmware, "Protocolo AlienFX API v5")
            self.tile_platform.set_metric(info.platform_hex, "Dell G-Series RGB")
            self.tile_zones.set_metric(
                f"{info.zones} zonas",
                f"{info.stored_animations} animações na flash",
            )
        else:
            self.tile_device.set_metric("Indisponível", report.selected_device_override or "Autodetecção")
            self.tile_fw.set_metric("—", "Sem resposta do controlador")
            self.tile_platform.set_metric("—")
            self.tile_zones.set_metric("—")

        # Brightness & Active Effect state
        applied_b = self.controller.device_mgr.last_applied_brightness
        if applied_b is not None:
            self.tile_brightness.set_metric(
                f"{applied_b}%",
                f"Aplicado nesta sessão (dim {brightness_to_dim(applied_b)})",
            )
        else:
            self.tile_brightness.set_metric(
                "Não disponível",
                "Hardware não suporta leitura; aplique brilho para sincronizar",
            )

        applied_cfg = self.controller.device_mgr.last_applied_config
        if applied_cfg is not None:
            self.tile_effect.set_metric(
                applied_cfg.summary_label(),
                "Aplicado nesta sessão",
            )
        elif report.config_file_args:
            self.tile_effect.set_metric(
                report.config_file_args,
                "Configurado em /etc/g7kbd.conf (boot)",
            )
        else:
            self.tile_effect.set_metric(
                "Não conhecido",
                "Nenhum efeito aplicado ainda nesta sessão",
            )
