# SPDX-License-Identifier: AGPL-3.0-or-later
"""Persistence manager covering Volatile, Systemd (/etc/g7kbd.conf), Flash (--save), and Power Slots (--slot)."""

from __future__ import annotations

import re
from pathlib import Path

from g7kbd_ui.core.cli_runner import G7KbdRunner
from g7kbd_ui.core.command_builder import CommandBuilder, SpecParser
from g7kbd_ui.core.systemd_manager import SystemdManager
from g7kbd_ui.models.device import ExecutionResult
from g7kbd_ui.models.effects import KeyboardLightingConfig

CONF_ARGS_RE = re.compile(r'^\s*ARGS\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\n#]*))', re.MULTILINE)


class PersistenceManager:
    """Manages temporary, systemd (/etc/g7kbd.conf), and controller flash persistence."""

    def __init__(
        self,
        runner: G7KbdRunner,
        systemd_mgr: SystemdManager,
        conf_path: Path | str = "/etc/g7kbd.conf",
    ) -> None:
        self.runner = runner
        self.systemd_mgr = systemd_mgr
        self.conf_path = Path(conf_path)

    def conf_exists(self) -> bool:
        return self.conf_path.is_file()

    def read_systemd_args(self) -> str | None:
        """Read `ARGS=...` from `/etc/g7kbd.conf` (no root required)."""
        if not self.conf_path.is_file():
            return None
        try:
            text = self.conf_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        m = CONF_ARGS_RE.search(text)
        if not m:
            return None
        raw = m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))
        return (raw or "").strip()

    def load_systemd_config_model(self, total_zones: int = 4) -> KeyboardLightingConfig | None:
        args_str = self.read_systemd_args()
        if not args_str:
            return None
        return SpecParser.parse_args_string(args_str, total_zones=total_zones)

    def save_systemd_config(
        self,
        config: KeyboardLightingConfig,
        active_zones: set[int] | None = None,
        total_zones: int = 4,
        restart_service: bool = True,
    ) -> ExecutionResult:
        args_value = CommandBuilder.format_systemd_conf_args(
            config,
            active_zones=active_zones,
            total_zones=total_zones,
        )
        return self.save_systemd_raw_args(args_value, restart_service=restart_service)

    def save_systemd_raw_args(self, args_value: str, restart_service: bool = True) -> ExecutionResult:
        helper_args = [
            "write-conf",
            "--path",
            str(self.conf_path),
            "--args",
            args_value.strip(),
        ]
        if restart_service:
            helper_args.append("--restart")
        return self.systemd_mgr.run_privileged(helper_args)

    def apply_volatile(
        self,
        config: KeyboardLightingConfig,
        active_zones: set[int] | None = None,
        total_zones: int = 4,
    ) -> ExecutionResult:
        argv = CommandBuilder.build_set_args(
            config,
            active_zones=active_zones,
            total_zones=total_zones,
            save=False,
            slot=None,
            device_override=self.runner.device_override,
            verbose=self.runner.verbose,
            dry_run=self.runner.dry_run,
        )
        return self.runner.run_args(argv, timeout_s=20.0)

    def apply_flash_save(
        self,
        config: KeyboardLightingConfig,
        active_zones: set[int] | None = None,
        total_zones: int = 4,
    ) -> ExecutionResult:
        """Write configuration to persistent controller flash (`--save`).

        Must only be invoked after explicit user confirmation in the UI!
        """
        argv = CommandBuilder.build_set_args(
            config,
            active_zones=active_zones,
            total_zones=total_zones,
            save=True,
            slot=None,
            device_override=self.runner.device_override,
            verbose=self.runner.verbose,
            dry_run=self.runner.dry_run,
        )
        # --save writes 5 flash slots with 1s sleep each (~6-8s total)
        return self.runner.run_args(argv, timeout_s=35.0)

    def apply_power_slot(
        self,
        slot_id: int,
        config: KeyboardLightingConfig,
        active_zones: set[int] | None = None,
        total_zones: int = 4,
    ) -> ExecutionResult:
        """Write configuration to a single persistent power-state flash slot (`--slot 0xXX`)."""
        argv = CommandBuilder.build_set_args(
            config,
            active_zones=active_zones,
            total_zones=total_zones,
            save=False,
            slot=slot_id,
            device_override=self.runner.device_override,
            verbose=self.runner.verbose,
            dry_run=self.runner.dry_run,
        )
        return self.runner.run_args(argv, timeout_s=25.0)
