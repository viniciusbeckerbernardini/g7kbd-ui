# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware discovery via sysfs, `g7kbd status` parser, and active session state tracker."""

from __future__ import annotations

import glob
import grp
import os
import re

from g7kbd_ui.core.cli_runner import G7KbdRunner
from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.models.constants import PRODUCT_IDS, VENDOR_ID
from g7kbd_ui.models.device import (
    CliErrorKind,
    ConnectionState,
    DeviceInfo,
    ExecutionResult,
    HidrawDeviceNode,
)
from g7kbd_ui.models.effects import KeyboardLightingConfig

HID_ID_RE = re.compile(r"([0-9A-Fa-f]{4}):0*([0-9A-Fa-f]{1,4}):0*([0-9A-Fa-f]{1,4})")


class DeviceManager:
    """Discovers AW-ELC hidraw devices, queries controller info, and tracks applied session state."""

    def __init__(self, runner: G7KbdRunner, sysfs_root: str = "/sys/class/hidraw") -> None:
        from g7kbd_ui.i18n import tr

        self.runner = runner
        self.sysfs_root = sysfs_root
        self.connection_state: ConnectionState = ConnectionState.DISCONNECTED
        self.device_info: DeviceInfo | None = None
        self.last_error_message: str = tr("Not checked yet.")

        # Controller hardware is write-only for active colors/brightness (docs/findings.md),
        # so we track what was applied in this session separately from boot config.
        self.last_applied_config: KeyboardLightingConfig | None = None
        self.last_applied_brightness: int | None = None

    def scan_hidraw_nodes(self) -> list[HidrawDeviceNode]:
        nodes: list[HidrawDeviceNode] = []
        pattern = os.path.join(self.sysfs_root, "hidraw*")
        for syspath in sorted(glob.glob(pattern)):
            dev_name = os.path.basename(syspath)
            dev_path = f"/dev/{dev_name}"
            hid_id = ""
            hid_name = ""
            vid: int | None = None
            pid: int | None = None
            try:
                with open(os.path.join(syspath, "device", "uevent"), encoding="utf-8", errors="replace") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("HID_ID="):
                            hid_id = line.split("=", 1)[1]
                            m = HID_ID_RE.search(hid_id)
                            if m:
                                vid = int(m.group(2), 16)
                                pid = int(m.group(3), 16)
                        elif line.startswith("HID_NAME="):
                            hid_name = line.split("=", 1)[1]
            except OSError:
                pass

            is_aw = vid == VENDOR_ID and (pid in PRODUCT_IDS)
            rw_ok = os.access(dev_path, os.R_OK | os.W_OK)
            nodes.append(
                HidrawDeviceNode(
                    path=dev_path,
                    hid_id=hid_id,
                    hid_name=hid_name,
                    vendor_id=vid,
                    product_id=pid,
                    is_aw_elc=is_aw,
                    readable_writable=rw_ok,
                )
            )
        return nodes

    @staticmethod
    def is_user_in_plugdev() -> bool:
        try:
            plugdev_gid = grp.getgrnam("plugdev").gr_gid
        except KeyError:
            return False
        return plugdev_gid in os.getgroups()

    @staticmethod
    def parse_status_output(stdout: str, simulated: bool = False) -> DeviceInfo | None:
        fields: dict[str, str] = {}
        for line in stdout.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith((">", "<")):
                continue
            if ":" in stripped:
                k, v = stripped.split(":", 1)
                fields[k.strip().lower()] = v.strip()

        if "firmware" not in fields or "zones" not in fields:
            return None

        try:
            platform_str = fields.get("platform id", "0x0000")
            platform_id = int(platform_str, 0)
            zones = int(fields.get("zones", "4").split()[0])
            anim_str = fields.get("animations", "0").split()[0]
            stored = int(anim_str)
            return DeviceInfo(
                device_path=fields.get("device", "/dev/hidraw?"),
                firmware=fields.get("firmware", "0.0.0"),
                platform_id=platform_id,
                zones=zones if zones > 0 else 4,
                stored_animations=stored,
                is_simulated=simulated,
            )
        except ValueError:
            return None

    def refresh_status(self) -> tuple[ConnectionState, DeviceInfo | None, ExecutionResult]:
        """Query `g7kbd status` and update connection state and device metadata."""
        # Note: in normal mode (dev_mock_mode=False), do NOT pass --dry-run to status so real hardware is tested!
        args = CommandBuilder.build_status_args(
            device_override=self.runner.device_override,
            verbose=self.runner.verbose,
            dry_run=False,
        )
        res = self.runner.run_args(args, timeout_s=10.0)

        if res.ok:
            info = self.parse_status_output(res.stdout, simulated=res.simulated)
            self.device_info = info
            if res.simulated:
                from g7kbd_ui.i18n import tr

                self.connection_state = ConnectionState.MOCK_DEV_MODE
                self.last_error_message = tr(
                    "Development Simulation (Mock/Dry-Run) active — no physical controller connected."
                )
            else:
                from g7kbd_ui.i18n import tr

                self.connection_state = ConnectionState.CONNECTED
                self.last_error_message = tr("AW-ELC controller connected and ready.")
            return self.connection_state, self.device_info, res

        self.device_info = None
        if res.error_kind == CliErrorKind.EXECUTABLE_NOT_FOUND:
            self.connection_state = ConnectionState.CLI_MISSING
        elif res.error_kind == CliErrorKind.PERMISSION_DENIED:
            self.connection_state = ConnectionState.PERMISSION_DENIED
        elif res.error_kind == CliErrorKind.DEVICE_NOT_FOUND:
            self.connection_state = ConnectionState.DISCONNECTED
        else:
            self.connection_state = ConnectionState.COMMUNICATION_ERROR

        self.last_error_message = res.user_message
        return self.connection_state, None, res

    def record_applied_config(self, config: KeyboardLightingConfig, res: ExecutionResult) -> None:
        if res.ok and not res.dry_run:
            self.last_applied_config = config.clone()
        elif res.ok and res.simulated:
            self.last_applied_config = config.clone()

    def record_applied_brightness(self, brightness_percent: int, res: ExecutionResult) -> None:
        if res.ok and (not res.dry_run or res.simulated):
            self.last_applied_brightness = max(0, min(100, int(brightness_percent)))
