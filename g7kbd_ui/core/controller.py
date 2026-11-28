# SPDX-License-Identifier: AGPL-3.0-or-later
"""Central application facade coordinating managers, diagnostics, and state."""

from __future__ import annotations

from pathlib import Path

from g7kbd_ui.core.cli_runner import G7KbdRunner
from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.core.device_manager import DeviceManager
from g7kbd_ui.core.logger import AppLogManager
from g7kbd_ui.core.persistence_manager import PersistenceManager
from g7kbd_ui.core.presets_manager import PresetManager
from g7kbd_ui.core.systemd_manager import SystemdManager
from g7kbd_ui.core.zones import ZoneManager
from g7kbd_ui.models.device import ConnectionState, DiagnosticReport, ExecutionResult
from g7kbd_ui.models.effects import (
    EffectStep,
    KeyboardLightingConfig,
    ZoneConfig,
)


class AppController:
    """High-level coordinator shared across UI views."""

    def __init__(
        self,
        *,
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
        dev_mock_mode: bool = False,
        presets_path: Path | str | None = None,
        conf_path: Path | str = "/etc/g7kbd.conf",
    ) -> None:
        self.logger = AppLogManager()
        self.runner = G7KbdRunner(
            logger=self.logger,
            device_override=device_override,
            verbose=verbose,
            dry_run=dry_run,
            dev_mock_mode=dev_mock_mode,
        )
        self.device_mgr = DeviceManager(self.runner)
        self.zone_mgr = ZoneManager(zone_count=4)
        self.preset_mgr = PresetManager(storage_path=presets_path)
        self.systemd_mgr = SystemdManager(logger=self.logger)
        self.persistence_mgr = PersistenceManager(
            runner=self.runner,
            systemd_mgr=self.systemd_mgr,
            conf_path=conf_path,
        )

        # Working draft lighting configuration edited in the UI
        self.working_config = KeyboardLightingConfig(
            zones={i: ZoneConfig(i, [EffectStep("color", ["00BFFF"])]) for i in range(4)},
            brightness_percent=100,
        )
        # Try pre-populating working draft from /etc/g7kbd.conf if present
        try:
            boot_cfg = self.persistence_mgr.load_systemd_config_model(total_zones=4)
            if boot_cfg is not None:
                boot_cfg.brightness_percent = 100
                self.working_config = boot_cfg
        except Exception:
            pass

        self.last_execution: ExecutionResult | None = None

    def apply_working_lighting(self, selected_only: bool = False) -> ExecutionResult:
        active = self.zone_mgr.selected_zones if selected_only else None
        res = self.persistence_mgr.apply_volatile(
            self.working_config,
            active_zones=active,
            total_zones=self.zone_mgr.zone_count,
        )
        self.last_execution = res
        self.device_mgr.record_applied_config(self.working_config, res)
        return res

    def apply_quick_effect(self, effect_name: str, colors: list[str] | None = None) -> ExecutionResult:
        for z in range(self.zone_mgr.zone_count):
            self.working_config.zones[z] = ZoneConfig(
                z,
                [
                    EffectStep(
                        effect_name,
                        list(colors or []),
                        self.working_config.defaults.period_ms,
                        self.working_config.defaults.tempo,
                    )
                ],
            )
        return self.apply_working_lighting(selected_only=False)

    def apply_brightness(
        self,
        brightness_percent: int,
        zones: set[int] | None = None,
    ) -> ExecutionResult:
        argv = CommandBuilder.build_dim_args(
            brightness_percent=brightness_percent,
            zones=zones,
            total_zones=self.zone_mgr.zone_count,
            device_override=self.runner.device_override,
            verbose=self.runner.verbose,
            dry_run=self.runner.dry_run,
        )
        res = self.runner.run_args(argv, timeout_s=15.0)
        self.last_execution = res
        if zones is None or zones == set(range(self.zone_mgr.zone_count)):
            self.working_config.brightness_percent = brightness_percent
            self.device_mgr.record_applied_brightness(brightness_percent, res)
        return res

    def reset_controller(self) -> ExecutionResult:
        argv = CommandBuilder.build_reset_args(
            device_override=self.runner.device_override,
            verbose=self.runner.verbose,
            dry_run=self.runner.dry_run,
        )
        res = self.runner.run_args(argv, timeout_s=15.0)
        self.last_execution = res
        return res

    def send_raw_packet(self, raw_hex: str, allow_dangerous: bool = False) -> ExecutionResult:
        argv = CommandBuilder.build_raw_args(
            raw_hex,
            allow_dangerous=allow_dangerous,
            device_override=self.runner.device_override,
            verbose=self.runner.verbose,
            dry_run=self.runner.dry_run,
        )
        res = self.runner.run_args(argv, timeout_s=15.0)
        self.last_execution = res
        return res

    def build_diagnostic_report(self, refresh_hardware: bool = True) -> DiagnosticReport:
        if refresh_hardware:
            state, info, res = self.device_mgr.refresh_status()
            self.last_execution = res
            if info and info.zones > 0:
                self.zone_mgr.set_zone_count(info.zones, self.working_config)
        else:
            state = self.device_mgr.connection_state
            info = self.device_mgr.device_info

        _prefix, exe_path, bundled = self.runner.resolve_executable()
        nodes = self.device_mgr.scan_hidraw_nodes()
        udev_ok = self.systemd_mgr.udev_rule_installed()
        hwdb_ok = self.systemd_mgr.hwdb_rule_installed()
        conf_exists = self.persistence_mgr.conf_exists()
        conf_args = self.persistence_mgr.read_systemd_args()
        hk_daemon = self.systemd_mgr.find_hotkey_daemon_path() is not None
        hk_levels = self.systemd_mgr.read_hotkey_dim_levels()
        kbd_event = self.systemd_mgr.detect_internal_keyboard_event()
        in_plugdev = self.device_mgr.is_user_in_plugdev()
        pkexec_ok = self.systemd_mgr.pkexec_path() is not None

        from g7kbd_ui.i18n import tr

        hints: list[str] = []
        if state == ConnectionState.CLI_MISSING:
            hints.append(tr("Install g7kbd with 'sudo ./install.sh' or install your distribution package."))
        elif state == ConnectionState.DISCONNECTED:
            hints.append(tr("Check whether your laptop has the USB RGB controller with: lsusb | grep 187c"))
            hints.append(
                tr("To explore the interface without physical hardware, enable 'Dev Simulation' in Diagnostics.")
            )
        elif state == ConnectionState.PERMISSION_DENIED:
            if not udev_ok:
                hints.append(tr("udev rule (60-dellg7-keyboard-lights.rules) is not installed. Run sudo ./install.sh."))
            else:
                hints.append(
                    tr("Reload udev rules (Diagnostics/Services tab) or add your user to the plugdev group.")
                )
        elif state == ConnectionState.COMMUNICATION_ERROR:
            hints.append(tr("The controller may have locked up from rapid packets. Use 'Reset Controller'."))
        elif state == ConnectionState.MOCK_DEV_MODE:
            hints.append(
                tr("Dev Simulation active: all commands validate and generate real HID packets via --dry-run without USB access.")
            )

        return DiagnosticReport(
            connection_state=state,
            status_message=self.device_mgr.last_error_message,
            executable_path=exe_path,
            using_bundled_script=bundled,
            device_info=info,
            selected_device_override=self.runner.device_override,
            detected_hidraw_nodes=nodes,
            udev_rule_installed=udev_ok,
            hwdb_rule_installed=hwdb_ok,
            config_file_exists=conf_exists,
            config_file_args=conf_args,
            hotkey_daemon_installed=hk_daemon,
            hotkey_dim_levels=hk_levels,
            internal_kbd_event_node=kbd_event,
            user_in_plugdev=in_plugdev,
            pkexec_available=pkexec_ok,
            remediation_hints=hints,
        )
