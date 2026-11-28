# SPDX-License-Identifier: AGPL-3.0-or-later
"""Main application window with sidebar navigation, persistent 4-zone visualizer, and async task coordination."""

from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QSize, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from g7kbd_ui import __display_name__, __version__
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.core.logger import LogEntry
from g7kbd_ui.i18n import SUPPORTED_LANGUAGES, get_i18n, tr
from g7kbd_ui.models.device import ConnectionState, DiagnosticReport, ExecutionResult
from g7kbd_ui.ui.theme import make_svg_icon
from g7kbd_ui.ui.views.brightness_view import BrightnessView
from g7kbd_ui.ui.views.chaining_view import ChainingView
from g7kbd_ui.ui.views.dashboard_view import DashboardView
from g7kbd_ui.ui.views.diagnostics_view import DiagnosticsView
from g7kbd_ui.ui.views.lighting_view import LightingView
from g7kbd_ui.ui.views.persistence_view import PersistenceView
from g7kbd_ui.ui.views.presets_view import PresetsView
from g7kbd_ui.ui.views.services_view import ServicesView
from g7kbd_ui.ui.widgets.keyboard_visualizer import KeyboardVisualizerWidget
from g7kbd_ui.ui.worker import TaskDispatcher


class MainWindow(QMainWindow):
    """Primary window of G7 RGB Command Center."""

    _log_bridged = pyqtSignal(object)

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.dispatcher = TaskDispatcher(self)
        self._current_page_key = "dashboard"
        self._last_report: DiagnosticReport | None = None

        self.setWindowTitle(f"{__display_name__} — g7kbd-ui v{__version__}")
        self.resize(1220, 840)
        self.setMinimumSize(980, 680)

        self.controller.logger.add_listener(self._on_log_from_any_thread)
        self.dispatcher.busy_changed.connect(self._on_busy_changed)

        self._build_ui(initial_page="dashboard")
        self.refresh_all_diagnostics()

    def _build_ui(self, initial_page: str = "dashboard") -> None:
        prev_visualizer = getattr(self, "visualizer", None)
        if prev_visualizer is not None:
            prev_visualizer.canvas.set_animation_enabled(False)
        prev_diag = getattr(self, "view_diagnostics", None)
        if prev_diag is not None:
            try:
                self._log_bridged.disconnect(prev_diag.append_log_entry)
            except TypeError:
                pass

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ----- Sidebar -----
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(258)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(14, 18, 14, 14)
        sb_lay.setSpacing(6)

        brand_title = QLabel("G7 RGB Control")
        brand_title.setObjectName("PageTitle")
        sb_lay.addWidget(brand_title)

        self.lbl_sidebar_conn = QLabel(tr("● Checking hardware…"))
        self.lbl_sidebar_conn.setObjectName("MutedLabel")
        sb_lay.addWidget(self.lbl_sidebar_conn)
        sb_lay.addSpacing(10)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, QPushButton] = {}
        self._page_indices: dict[str, int] = {}

        nav_items = [
            ("dashboard", tr("Dashboard"), "dashboard"),
            ("lighting", tr("Zones & Effects"), "keyboard"),
            ("chaining", tr("Chained Animations"), "chain"),
            ("brightness", tr("Brightness & Fn+F10"), "brightness"),
            ("presets", tr("Presets"), "presets"),
            ("persistence", tr("Persistence & Slots"), "persistence"),
            ("services", tr("Linux Services"), "services"),
            ("diagnostics", tr("Diagnostics & Raw"), "diagnostics"),
        ]
        for idx, (key, title, icon_name) in enumerate(nav_items):
            btn = QPushButton(f"  {title.replace('&', '&&')}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setIcon(make_svg_icon(icon_name, "#9AA6B8", 18))
            btn.setIconSize(QSize(18, 18))
            btn.clicked.connect(lambda _c=False, k=key: self.navigate_to(k))
            self._nav_group.addButton(btn)
            self._nav_buttons[key] = btn
            self._page_indices[key] = idx
            sb_lay.addWidget(btn)

        sb_lay.addStretch()

        # Language switcher row
        lang_row = QHBoxLayout()
        lang_row.setSpacing(6)
        lbl_lang = QLabel(tr("Language:"))
        lbl_lang.setObjectName("MutedLabel")
        lang_row.addWidget(lbl_lang)

        self.combo_lang = QComboBox()
        i18n = get_i18n()
        current_pref = i18n.preference
        for code, display in SUPPORTED_LANGUAGES.items():
            label = tr("Auto (System)") if code == "auto" else display
            self.combo_lang.addItem(label, code)
        pref_idx = self.combo_lang.findData(current_pref)
        if pref_idx >= 0:
            self.combo_lang.setCurrentIndex(pref_idx)
        self.combo_lang.currentIndexChanged.connect(self._on_language_combo_changed)
        lang_row.addWidget(self.combo_lang, 1)
        sb_lay.addLayout(lang_row)

        # Quick power row at bottom of sidebar
        q_row = QHBoxLayout()
        btn_q_on = QPushButton("100%")
        btn_q_on.setToolTip(tr("Instant maximum brightness (g7kbd dim 0)"))
        btn_q_on.clicked.connect(lambda: self._run_brightness(100, None))
        q_row.addWidget(btn_q_on)

        btn_q_off = QPushButton("Off")
        btn_q_off.setToolTip(tr("Turn off backlight (g7kbd dim 100)"))
        btn_q_off.clicked.connect(lambda: self._run_brightness(0, None))
        q_row.addWidget(btn_q_off)
        sb_lay.addLayout(q_row)

        lbl_ver = QLabel(f"g7kbd-ui v{__version__} • AGPL-3.0+")
        lbl_ver.setObjectName("MutedLabel")
        sb_lay.addWidget(lbl_ver)

        main_layout.addWidget(sidebar)

        # ----- Right Content Workspace -----
        workspace = QWidget()
        ws_lay = QVBoxLayout(workspace)
        ws_lay.setContentsMargins(18, 14, 18, 10)
        ws_lay.setSpacing(12)

        # Persistent Interactive 4-Zone Dell G-Series Keyboard Visualizer
        self.visualizer = KeyboardVisualizerWidget(
            self.controller.zone_mgr,
            self.controller.working_config,
        )
        self.visualizer.selection_changed.connect(self._on_zone_selection_changed)
        ws_lay.addWidget(self.visualizer)

        # Stacked Feature Views
        self.stack = QStackedWidget()
        self.view_dashboard = DashboardView(self.controller)
        self.view_lighting = LightingView(self.controller)
        self.view_chaining = ChainingView(self.controller)
        self.view_brightness = BrightnessView(self.controller)
        self.view_presets = PresetsView(self.controller)
        self.view_persistence = PersistenceView(self.controller)
        self.view_services = ServicesView(self.controller)
        self.view_diagnostics = DiagnosticsView(self.controller)

        for v in (
            self.view_dashboard,
            self.view_lighting,
            self.view_chaining,
            self.view_brightness,
            self.view_presets,
            self.view_persistence,
            self.view_services,
            self.view_diagnostics,
        ):
            self.stack.addWidget(v)
        ws_lay.addWidget(self.stack, 1)

        # Footer Status Strip
        footer = QFrame()
        footer.setObjectName("SubCard")
        f_lay = QHBoxLayout(footer)
        f_lay.setContentsMargins(12, 6, 12, 6)

        self.lbl_status_msg = QLabel(tr("Ready."))
        self.lbl_status_msg.setObjectName("MutedLabel")
        f_lay.addWidget(self.lbl_status_msg, 1)

        self.lbl_mode_badges = QLabel("")
        self.lbl_mode_badges.setObjectName("CodePill")
        self.lbl_mode_badges.hide()
        f_lay.addWidget(self.lbl_mode_badges)

        ws_lay.addWidget(footer)
        main_layout.addWidget(workspace, 1)

        self._log_bridged.connect(self.view_diagnostics.append_log_entry)
        self._connect_view_signals()

        target_page = initial_page if initial_page in self._page_indices else "dashboard"
        self._current_page_key = target_page
        self._nav_buttons[target_page].setChecked(True)
        self.stack.setCurrentIndex(self._page_indices[target_page])
        self.visualizer.setVisible(target_page not in ("services", "diagnostics"))
        self._update_mode_badges()

    def _on_language_combo_changed(self, idx: int) -> None:
        code = self.combo_lang.itemData(idx)
        if code:
            self.set_language(str(code))

    def set_language(self, lang_code: str) -> None:
        """Switch UI language live, persist user preference, and refresh all views."""
        page = self._current_page_key
        get_i18n().save_preference(lang_code)
        self._build_ui(initial_page=page)
        report = self.controller.build_diagnostic_report(refresh_hardware=False)
        self._apply_diagnostic_report_to_views(report)

    def _on_log_from_any_thread(self, entry: LogEntry) -> None:
        self._log_bridged.emit(entry)

    def _connect_view_signals(self) -> None:
        # Dashboard
        self.view_dashboard.request_quick_effect.connect(self._run_quick_effect)
        self.view_dashboard.request_brightness.connect(lambda b: self._run_brightness(b, None))
        self.view_dashboard.request_refresh.connect(self.refresh_all_diagnostics)
        self.view_dashboard.request_navigate.connect(self.navigate_to)
        self.view_dashboard.request_enable_mock.connect(self._enable_mock_mode)

        # Lighting
        self.view_lighting.config_modified.connect(self._on_working_config_modified)
        self.view_lighting.request_apply_selected.connect(lambda: self._run_apply_lighting(True))
        self.view_lighting.request_apply_all.connect(lambda: self._run_apply_lighting(False))

        # Chaining
        self.view_chaining.config_modified.connect(self._on_working_config_modified)
        self.view_chaining.request_apply_selected.connect(lambda: self._run_apply_lighting(True))
        self.view_chaining.request_apply_all.connect(lambda: self._run_apply_lighting(False))

        # Brightness & Fn+F10
        self.view_brightness.preview_brightness_changed.connect(self._on_preview_brightness)
        self.view_brightness.request_apply_brightness.connect(self._run_brightness)
        self.view_brightness.request_save_hotkey_levels.connect(self._run_save_hotkey_levels)

        # Presets
        self.view_presets.request_apply_preset.connect(self._run_apply_preset)
        self.view_presets.preset_loaded_to_editor.connect(self._sync_all_editors)

        # Persistence & Power Slots
        self.view_persistence.request_apply_volatile.connect(lambda: self._run_apply_lighting(False))
        self.view_persistence.request_save_systemd.connect(self._run_save_systemd)
        self.view_persistence.request_flash_save.connect(self._run_flash_save)
        self.view_persistence.request_flash_slot.connect(self._run_flash_slot)
        self.view_persistence.config_loaded_from_systemd.connect(self._sync_all_editors)

        # Services
        self.view_services.request_service_action.connect(self._run_service_action)
        self.view_services.request_reload_udev.connect(self._run_reload_udev)
        self.view_services.request_refresh.connect(self.refresh_all_diagnostics)
        self.view_services.request_open_brightness.connect(lambda: self.navigate_to("brightness"))

        # Diagnostics
        self.view_diagnostics.request_status.connect(self.refresh_all_diagnostics)
        self.view_diagnostics.request_reset.connect(self._run_reset_controller)
        self.view_diagnostics.request_raw_packet.connect(self._run_raw_packet)
        self.view_diagnostics.modes_changed.connect(self._on_modes_changed)

    def navigate_to(self, page_key: str) -> None:
        if page_key not in self._page_indices:
            return
        self._current_page_key = page_key
        idx = self._page_indices[page_key]
        self._nav_buttons[page_key].setChecked(True)

        # Hide keyboard visualizer on Services/Diagnostics so tables & logs get full height
        self.visualizer.setVisible(page_key not in ("services", "diagnostics"))

        if self.stack.currentIndex() == idx:
            return

        prev_anim = getattr(self, "_active_fade_anim", None)
        if prev_anim is not None:
            prev_anim.stop()
        for i in range(self.stack.count()):
            w = self.stack.widget(i)
            if w is not None and w.graphicsEffect() is not None:
                w.setGraphicsEffect(None)

        target_widget = self.stack.widget(idx)
        self.stack.setCurrentIndex(idx)

        # Subtle smooth fade-in transition
        eff = QGraphicsOpacityEffect(target_widget)
        target_widget.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(140)
        anim.setStartValue(0.35)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda w=target_widget: w.setGraphicsEffect(None))
        anim.start()
        self._active_fade_anim = anim

    def _on_zone_selection_changed(self, _zones: set[int]) -> None:
        self.view_lighting.load_from_selected_zone()
        self.view_chaining.load_from_selected_zone()

    def _on_working_config_modified(self) -> None:
        self.visualizer.refresh_from_state(self.controller.working_config)
        self.view_persistence.sync_from_working_config()

    def _on_preview_brightness(self, val: int) -> None:
        self.controller.working_config.brightness_percent = val
        self.visualizer.refresh_from_state(self.controller.working_config)

    def _sync_all_editors(self) -> None:
        self.visualizer.refresh_from_state(self.controller.working_config)
        self.view_lighting.load_from_selected_zone()
        self.view_chaining.load_from_selected_zone()
        self.view_persistence.sync_from_working_config()

    def _on_busy_changed(self, busy: bool, desc: str) -> None:
        if busy and desc:
            self.lbl_status_msg.setText(f"⏳ {desc}")

    def _update_mode_badges(self) -> None:
        badges: list[str] = []
        if self.controller.runner.dev_mock_mode:
            badges.append(tr("DEV SIMULATION"))
        if self.controller.runner.dry_run:
            badges.append("DRY-RUN")
        if self.controller.runner.verbose:
            badges.append("VERBOSE")
        if self.controller.runner.device_override:
            badges.append(self.controller.runner.device_override)
        if badges:
            self.lbl_mode_badges.setText(" | ".join(badges))
            self.lbl_mode_badges.show()
        else:
            self.lbl_mode_badges.hide()

    def _handle_execution_feedback(self, res: ExecutionResult, refresh_dashboard: bool = True) -> None:
        self.view_diagnostics.show_execution_result(res)
        prefix = "✔" if res.ok else "✕"
        self.lbl_status_msg.setText(f"{prefix} {res.user_message} ({res.duration_ms:.0f} ms)")
        if refresh_dashboard:
            report = self.controller.build_diagnostic_report(refresh_hardware=False)
            self.view_dashboard.update_from_report(report)
        if not res.ok:
            QMessageBox.warning(self, tr("Execution Warning"), res.user_message)

    def _apply_diagnostic_report_to_views(self, report: DiagnosticReport) -> None:
        self._last_report = report
        state = report.connection_state
        if state == ConnectionState.CONNECTED:
            self.lbl_sidebar_conn.setText(tr("● Controller Connected"))
            self.lbl_sidebar_conn.setStyleSheet("color: #2ECC71; font-size: 12px;")
        elif state == ConnectionState.MOCK_DEV_MODE:
            self.lbl_sidebar_conn.setText(tr("◆ Simulation Mode Active"))
            self.lbl_sidebar_conn.setStyleSheet("color: #F39C12; font-size: 12px;")
        else:
            self.lbl_sidebar_conn.setText(tr("○ Hardware Unavailable"))
            self.lbl_sidebar_conn.setStyleSheet("color: #E74C3C; font-size: 12px;")

        self.view_dashboard.update_from_report(report)
        self.view_services.refresh_view(report)
        self.view_diagnostics.refresh_from_report(report)
        self.view_persistence.refresh_state()
        self.view_brightness.refresh_hotkey_state()
        if self.controller.last_execution is not None:
            self.view_diagnostics.show_execution_result(self.controller.last_execution)
        self.lbl_status_msg.setText(report.status_message)

    # ----- Async actions -----

    def refresh_all_diagnostics(self) -> None:
        def _work() -> DiagnosticReport:
            return self.controller.build_diagnostic_report(refresh_hardware=True)

        self.dispatcher.run_task(
            _work,
            on_done=self._apply_diagnostic_report_to_views,
            description=tr("Querying controller status and services…"),
        )

    def _enable_mock_mode(self) -> None:
        self.controller.runner.dev_mock_mode = True
        self._update_mode_badges()
        self.refresh_all_diagnostics()

    def _on_modes_changed(self) -> None:
        self._update_mode_badges()
        self.refresh_all_diagnostics()

    def _run_apply_lighting(self, selected_only: bool) -> None:
        self.dispatcher.run_task(
            lambda: self.controller.apply_working_lighting(selected_only=selected_only),
            on_done=self._handle_execution_feedback,
            description=tr("Applying RGB lighting to keyboard…"),
        )

    def _run_quick_effect(self, effect_name: str, colors: list[str]) -> None:
        def _done(res: ExecutionResult) -> None:
            self._sync_all_editors()
            self._handle_execution_feedback(res)

        self.dispatcher.run_task(
            lambda: self.controller.apply_quick_effect(effect_name, colors),
            on_done=_done,
            description=tr("Applying quick effect '{effect}'…", effect=effect_name),
        )

    def _run_brightness(self, brightness_val: int, zones: set[int] | None) -> None:
        def _done(res: ExecutionResult) -> None:
            self.visualizer.refresh_from_state(self.controller.working_config)
            self._handle_execution_feedback(res)

        self.dispatcher.run_task(
            lambda: self.controller.apply_brightness(brightness_val, zones=zones),
            on_done=_done,
            description=tr("Setting brightness to {val}%…", val=brightness_val),
        )

    def _run_apply_preset(self, preset_id: str) -> None:
        preset = self.controller.preset_mgr.get_preset(preset_id)
        if preset is None:
            return
        self.controller.working_config = preset.config.clone()
        self._sync_all_editors()

        def _work() -> ExecutionResult:
            res = self.controller.apply_working_lighting(selected_only=False)
            if res.ok and preset.config.brightness_percent is not None:
                self.controller.apply_brightness(preset.config.brightness_percent, zones=None)
            return res

        self.dispatcher.run_task(
            _work,
            on_done=self._handle_execution_feedback,
            description=tr("Applying preset '{name}'…", name=preset.name),
        )

    def _run_save_systemd(self, args_str: str, restart_svc: bool) -> None:
        def _done(res: ExecutionResult) -> None:
            self.view_persistence.refresh_state()
            self._handle_execution_feedback(res)

        self.dispatcher.run_task(
            lambda: self.controller.persistence_mgr.save_systemd_raw_args(
                args_str, restart_service=restart_svc
            ),
            on_done=_done,
            description=tr("Writing /etc/g7kbd.conf via PolicyKit…"),
        )

    def _run_flash_save(self) -> None:
        self.dispatcher.run_task(
            lambda: self.controller.persistence_mgr.apply_flash_save(
                self.controller.working_config,
                total_zones=self.controller.zone_mgr.zone_count,
            ),
            on_done=self._handle_execution_feedback,
            description=tr("Writing to controller flash memory (--save, ~6s)…"),
        )

    def _run_flash_slot(self, slot_id: int) -> None:
        self.dispatcher.run_task(
            lambda: self.controller.persistence_mgr.apply_power_slot(
                slot_id,
                self.controller.working_config,
                total_zones=self.controller.zone_mgr.zone_count,
            ),
            on_done=self._handle_execution_feedback,
            description=tr("Writing to power slot 0x{slot:02X}…", slot=slot_id),
        )

    def _run_save_hotkey_levels(self, dim_levels: list[int]) -> None:
        def _done(res: ExecutionResult) -> None:
            self.view_brightness.refresh_hotkey_state()
            self._handle_execution_feedback(res)

        self.dispatcher.run_task(
            lambda: self.controller.systemd_mgr.update_hotkey_dim_levels(dim_levels, True),
            on_done=_done,
            description=tr("Updating Fn+F10 cycle via PolicyKit…"),
        )

    def _run_service_action(self, unit_name: str, action: str) -> None:
        def _done(res: ExecutionResult) -> None:
            self._handle_execution_feedback(res, refresh_dashboard=False)
            self.refresh_all_diagnostics()

        self.dispatcher.run_task(
            lambda: self.controller.systemd_mgr.control_service(unit_name, action),
            on_done=_done,
            description=tr(
                "Running 'systemctl {action} {unit}' via PolicyKit…",
                action=action,
                unit=unit_name,
            ),
        )

    def _run_reload_udev(self) -> None:
        def _done(res: ExecutionResult) -> None:
            self._handle_execution_feedback(res, refresh_dashboard=False)
            self.refresh_all_diagnostics()

        self.dispatcher.run_task(
            self.controller.systemd_mgr.reload_udev_rules,
            on_done=_done,
            description=tr("Reloading udev rules via PolicyKit…"),
        )

    def _run_reset_controller(self) -> None:
        self.dispatcher.run_task(
            self.controller.reset_controller,
            on_done=self._handle_execution_feedback,
            description=tr("Sending reset command to RGB controller…"),
        )

    def _run_raw_packet(self, raw_hex: str) -> None:
        self.dispatcher.run_task(
            lambda: self.controller.send_raw_packet(raw_hex, allow_dangerous=False),
            on_done=self._handle_execution_feedback,
            description=tr("Sending raw packet [{hex}]…", hex=raw_hex),
        )

    def closeEvent(self, event) -> None:
        self.visualizer.canvas.set_animation_enabled(False)
        self.controller.logger.remove_listener(self._on_log_from_any_thread)
        self.dispatcher.wait_for_done(2000)
        super().closeEvent(event)
