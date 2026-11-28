# SPDX-License-Identifier: AGPL-3.0-or-later
"""5.11 Diagnostics & Advanced Tools View: Status, Reset, /dev/hidrawN override, Verbose/Dry-Run/Mock, Raw Packets, Logs."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui.core.command_builder import CommandBuilder, DangerousCommandError
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.core.logger import LogEntry
from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import SAFE_RAW_TEMPLATES
from g7kbd_ui.models.device import DiagnosticReport, ExecutionResult


class DiagnosticsView(QWidget):
    """Advanced diagnostic inspector, manual hidraw selector, raw packet console, and live log viewer."""

    request_status = pyqtSignal()
    request_reset = pyqtSignal()
    request_raw_packet = pyqtSignal(str)
    modes_changed = pyqtSignal()

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._syncing = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(4, 4, 8, 12)
        root.setSpacing(14)

        # Card 1: Execution Modes, Manual /dev/hidrawN Selector, Status & Reset
        ctrl_card = QFrame()
        ctrl_card.setObjectName("Card")
        c_lay = QVBoxLayout(ctrl_card)
        c_lay.setContentsMargins(16, 14, 16, 14)
        c_lay.setSpacing(10)

        lbl_title = QLabel(tr("Diagnostics, Device Selection & Execution Modes"))
        lbl_title.setObjectName("CardTitle")
        c_lay.addWidget(lbl_title)

        dev_row = QHBoxLayout()
        lbl_dev = QLabel(tr("HID Device (-d):"))
        dev_row.addWidget(lbl_dev)

        self.combo_device = QComboBox()
        self.combo_device.currentIndexChanged.connect(self._on_device_combo_changed)
        dev_row.addWidget(self.combo_device, 3)

        self.edit_custom_dev = QLineEdit()
        self.edit_custom_dev.setPlaceholderText(tr("/dev/hidraw4 (empty = auto-detect)"))
        self.edit_custom_dev.editingFinished.connect(self._on_custom_dev_edited)
        dev_row.addWidget(self.edit_custom_dev, 2)
        c_lay.addLayout(dev_row)

        modes_row = QHBoxLayout()
        self.chk_verbose = QCheckBox(tr("Verbose (-v)"))
        self.chk_verbose.setToolTip(tr("Prints all 33-byte HID packets sent and received"))
        self.chk_verbose.toggled.connect(self._on_modes_toggled)
        modes_row.addWidget(self.chk_verbose)

        self.chk_dry_run = QCheckBox(tr("Dry-Run (--dry-run)"))
        self.chk_dry_run.setToolTip(tr("Generates packets without writing to USB"))
        self.chk_dry_run.toggled.connect(self._on_modes_toggled)
        modes_row.addWidget(self.chk_dry_run)

        self.chk_dev_mock = QCheckBox(tr("Dev Simulation"))
        self.chk_dev_mock.setToolTip(tr("Allows testing the full UI without physical hardware connected"))
        self.chk_dev_mock.toggled.connect(self._on_modes_toggled)
        modes_row.addWidget(self.chk_dev_mock)
        modes_row.addStretch()

        btn_status = QPushButton(tr("Query Status"))
        btn_status.setObjectName("PrimaryButton")
        btn_status.clicked.connect(self.request_status.emit)
        modes_row.addWidget(btn_status)

        btn_reset = QPushButton(tr("Reset Controller"))
        btn_reset.setObjectName("DangerButton")
        btn_reset.setToolTip(tr("Unlocks the USB controller if it stopped responding"))
        btn_reset.clicked.connect(self._confirm_reset)
        modes_row.addWidget(btn_reset)
        c_lay.addLayout(modes_row)

        # Detailed Hardware Info Grid
        self.info_grid = QGridLayout()
        self.info_grid.setSpacing(6)
        self.info_grid.setColumnStretch(1, 1)
        self.lbl_exe_info = QLabel()
        self.lbl_hid_nodes = QLabel()
        self.lbl_fw_detail = QLabel()
        for r_idx, (cap, w) in enumerate(
            [
                (tr("Active g7kbd executable:"), self.lbl_exe_info),
                (tr("Detected /dev/hidraw nodes:"), self.lbl_hid_nodes),
                (tr("Hardware response:"), self.lbl_fw_detail),
            ]
        ):
            lbl_c = QLabel(cap)
            lbl_c.setObjectName("MutedLabel")
            self.info_grid.addWidget(lbl_c, r_idx, 0)
            w.setWordWrap(True)
            w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            self.info_grid.addWidget(w, r_idx, 1)
        c_lay.addLayout(self.info_grid)
        root.addWidget(ctrl_card)

        # Card 2: Advanced Raw Protocol Access (`g7kbd raw`)
        raw_card = QFrame()
        raw_card.setObjectName("Card")
        r_lay = QVBoxLayout(raw_card)
        r_lay.setContentsMargins(16, 14, 16, 14)
        r_lay.setSpacing(10)

        lbl_raw = QLabel(tr("Advanced Tool: Raw Hexadecimal Packet Sender (g7kbd raw)"))
        lbl_raw.setObjectName("CardTitle")
        r_lay.addWidget(lbl_raw)

        warn = QFrame()
        warn.setObjectName("BannerWarning")
        w_lay = QVBoxLayout(warn)
        w_lay.setContentsMargins(12, 8, 12, 8)
        lbl_w = QLabel(
            tr(
                "Advanced Use: sends raw HID packets (zero-padded to 33 bytes, starting with 0x03) directly to the AW-ELC controller. Malformed packets may temporarily lock up the controller (recover with Reset). Destructive command 0xFF (Erase Flash) is blocked for safety."
            )
        )
        lbl_w.setWordWrap(True)
        w_lay.addWidget(lbl_w)
        r_lay.addWidget(warn)

        tpl_row = QHBoxLayout()
        lbl_tpl = QLabel(tr("Safe read-only queries:"))
        lbl_tpl.setObjectName("MutedLabel")
        tpl_row.addWidget(lbl_tpl)

        self.combo_raw_tpl = QComboBox()
        self.combo_raw_tpl.addItem(tr("Select packet template…"), userData="")
        for title, hex_bytes, desc in SAFE_RAW_TEMPLATES:
            self.combo_raw_tpl.addItem(
                f"{tr(title)} — [{hex_bytes}] ({tr(desc)})", userData=hex_bytes
            )
        self.combo_raw_tpl.currentIndexChanged.connect(self._on_raw_template_picked)
        tpl_row.addWidget(self.combo_raw_tpl, 1)
        r_lay.addLayout(tpl_row)

        raw_in_row = QHBoxLayout()
        self.edit_raw_hex = QLineEdit("03 20 00")
        self.edit_raw_hex.setPlaceholderText(tr("Space-separated hex bytes, e.g.: 03 20 02"))
        raw_in_row.addWidget(self.edit_raw_hex, 1)

        btn_send_raw = QPushButton(tr("Send Raw Packet"))
        btn_send_raw.setObjectName("DangerButton")
        btn_send_raw.clicked.connect(self._on_send_raw)
        raw_in_row.addWidget(btn_send_raw)
        r_lay.addLayout(raw_in_row)

        self.txt_raw_reply = QPlainTextEdit()
        self.txt_raw_reply.setReadOnly(True)
        self.txt_raw_reply.setMaximumHeight(90)
        self.txt_raw_reply.setPlaceholderText(tr("The 33-byte controller reply will appear here…"))
        r_lay.addWidget(self.txt_raw_reply)
        root.addWidget(raw_card)

        # Card 3: Last Command Inspector & Application Log Console
        log_card = QFrame()
        log_card.setObjectName("Card")
        l_lay = QVBoxLayout(log_card)
        l_lay.setContentsMargins(16, 14, 16, 14)
        l_lay.setSpacing(8)

        l_top = QHBoxLayout()
        lbl_log = QLabel(tr("Command Output & Application Log Console"))
        lbl_log.setObjectName("CardTitle")
        l_top.addWidget(lbl_log)
        l_top.addStretch()

        btn_copy = QPushButton(tr("Copy Logs"))
        btn_copy.clicked.connect(self._copy_logs)
        l_top.addWidget(btn_copy)

        btn_export = QPushButton(tr("Export Logs…"))
        btn_export.clicked.connect(self._export_logs)
        l_top.addWidget(btn_export)

        btn_clear = QPushButton(tr("Clear Console"))
        btn_clear.clicked.connect(self._clear_logs)
        l_top.addWidget(btn_clear)
        l_lay.addLayout(l_top)

        self.lbl_last_cmd = QLabel(tr("Last command: none executed yet"))
        self.lbl_last_cmd.setObjectName("CodePill")
        self.lbl_last_cmd.setWordWrap(True)
        self.lbl_last_cmd.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        l_lay.addWidget(self.lbl_last_cmd)

        self.txt_console = QPlainTextEdit()
        self.txt_console.setReadOnly(True)
        self.txt_console.setMinimumHeight(190)
        l_lay.addWidget(self.txt_console)

        root.addWidget(log_card)

        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Populate existing logs and subscribe
        for entry in self.controller.logger.entries():
            self.append_log_entry(entry)

    def refresh_from_report(self, report: DiagnosticReport) -> None:
        self._syncing = True
        try:
            self.chk_verbose.setChecked(self.controller.runner.verbose)
            self.chk_dry_run.setChecked(self.controller.runner.dry_run)
            self.chk_dev_mock.setChecked(self.controller.runner.dev_mock_mode)

            self.combo_device.clear()
            self.combo_device.addItem(tr("Auto-detect (Default)"), userData="")
            for node in report.detected_hidraw_nodes:
                aw_tag = " ★ AW-ELC" if node.is_aw_elc else ""
                perm_tag = "RW" if node.readable_writable else tr("No permission")
                label = f"{node.path} — {node.hid_name or node.hid_id}{aw_tag} [{perm_tag}]"
                self.combo_device.addItem(label, userData=node.path)

            override = report.selected_device_override or ""
            idx = self.combo_device.findData(override)
            if idx >= 0:
                self.combo_device.setCurrentIndex(idx)
            self.edit_custom_dev.setText(override)

            if report.executable_path:
                kind = tr(" (bundled script)") if report.using_bundled_script else tr(" (system installed)")
                self.lbl_exe_info.setText(f"{report.executable_path}{kind}")
            else:
                self.lbl_exe_info.setText(tr("Not found!"))

            if report.detected_hidraw_nodes:
                summary = ", ".join(
                    f"{n.path} ({'AW-ELC' if n.is_aw_elc else (n.hid_name or 'HID')})"
                    for n in report.detected_hidraw_nodes
                )
                self.lbl_hid_nodes.setText(summary)
            else:
                self.lbl_hid_nodes.setText(tr("No /sys/class/hidraw nodes detected in this environment."))

            if report.device_info:
                di = report.device_info
                self.lbl_fw_detail.setText(
                    tr(
                        "Device: {dev} | Firmware: {fw} | Platform ID: {plat} | Zones: {zones} | Stored animations: {anims}",
                        dev=di.device_path,
                        fw=di.firmware,
                        plat=di.platform_hex,
                        zones=di.zones,
                        anims=di.stored_animations,
                    )
                )
            else:
                self.lbl_fw_detail.setText(report.status_message)
        finally:
            self._syncing = False

    def show_execution_result(self, res: ExecutionResult) -> None:
        status = "OK" if res.ok else tr("ERROR ({code})", code=res.returncode)
        self.lbl_last_cmd.setText(
            f"[{status} | {res.duration_ms:.1f} ms]  {res.formatted_command}"
        )
        if "raw" in res.argv and res.ok and res.stdout.strip():
            lines = [
                ln for ln in res.stdout.splitlines() if not ln.strip().startswith((">", "<"))
            ]
            reply_hex = lines[-1].strip() if lines else res.stdout.strip()
            bytes_tokens = reply_hex.split()
            indexed = "  ".join(f"[{i:02d}]{b}" for i, b in enumerate(bytes_tokens[:12]))
            self.txt_raw_reply.setPlainText(f"Hex (33B): {reply_hex}\nBytes 0..11: {indexed}")

    def append_log_entry(self, entry: LogEntry) -> None:
        self.txt_console.appendPlainText(entry.format_line())

    def _on_device_combo_changed(self) -> None:
        if self._syncing:
            return
        val = str(self.combo_device.currentData() or "").strip()
        self.edit_custom_dev.setText(val)
        self.controller.runner.device_override = val or None
        self.modes_changed.emit()

    def _on_custom_dev_edited(self) -> None:
        if self._syncing:
            return
        val = self.edit_custom_dev.text().strip()
        if val and not val.startswith("/dev/"):
            QMessageBox.warning(
                self,
                tr("Invalid Path"),
                tr("Manual device path must start with /dev/ (e.g. /dev/hidraw4)."),
            )
            return
        self.controller.runner.device_override = val or None
        self.modes_changed.emit()

    def _on_modes_toggled(self) -> None:
        if self._syncing:
            return
        self.controller.runner.verbose = self.chk_verbose.isChecked()
        self.controller.runner.dry_run = self.chk_dry_run.isChecked()
        self.controller.runner.dev_mock_mode = self.chk_dev_mock.isChecked()
        self.modes_changed.emit()

    def _confirm_reset(self) -> None:
        ans = QMessageBox.question(
            self,
            tr("Reset RGB Controller"),
            tr(
                "Send reset command (0x28) to the AW-ELC controller?\nThis reinitializes volatile state if the controller became unresponsive."
            ),
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.request_reset.emit()

    def _on_raw_template_picked(self) -> None:
        tpl = str(self.combo_raw_tpl.currentData() or "")
        if tpl:
            self.edit_raw_hex.setText(tpl)

    def _on_send_raw(self) -> None:
        raw_txt = self.edit_raw_hex.text().strip()
        try:
            CommandBuilder.parse_raw_hex_bytes(raw_txt, allow_dangerous=False)
        except DangerousCommandError as exc:
            QMessageBox.critical(self, tr("Destructive Command Blocked"), str(exc))
            return
        except ValueError as exc:
            QMessageBox.warning(self, tr("Invalid Hexadecimal Packet"), str(exc))
            return
        self.request_raw_packet.emit(raw_txt)

    def _copy_logs(self) -> None:
        cb = QGuiApplication.clipboard()
        if cb is not None:
            cb.setText(self.controller.logger.export_text())

    def _export_logs(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Export Log Console"),
            "g7kbd-ui.log",
            tr("Log Files (*.log *.txt)"),
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.controller.logger.export_text() + "\n")

    def _clear_logs(self) -> None:
        self.controller.logger.clear()
        self.txt_console.clear()
