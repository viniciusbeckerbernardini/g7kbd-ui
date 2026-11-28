# SPDX-License-Identifier: AGPL-3.0-or-later
"""Models for hardware discovery, connection status, CLI execution results, and diagnostics."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ConnectionState(str, Enum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    PERMISSION_DENIED = "permission_denied"
    CLI_MISSING = "cli_missing"
    COMMUNICATION_ERROR = "communication_error"
    MOCK_DEV_MODE = "mock_dev_mode"


class CliErrorKind(str, Enum):
    NONE = "none"
    EXECUTABLE_NOT_FOUND = "executable_not_found"
    DEVICE_NOT_FOUND = "device_not_found"
    PERMISSION_DENIED = "permission_denied"
    USB_COMMUNICATION_ERROR = "usb_communication_error"
    INVALID_ARGUMENT = "invalid_argument"
    TIMEOUT = "timeout"
    CONTROLLER_ERROR = "controller_error"
    PRIVILEGE_CANCELLED = "privilege_cancelled"
    PRIVILEGE_FAILED = "privilege_failed"


@dataclass
class HidrawDeviceNode:
    path: str
    hid_id: str = ""
    hid_name: str = ""
    vendor_id: int | None = None
    product_id: int | None = None
    is_aw_elc: bool = False
    readable_writable: bool = False


@dataclass
class DeviceInfo:
    device_path: str
    firmware: str
    platform_id: int
    zones: int
    stored_animations: int
    is_simulated: bool = False

    @property
    def platform_hex(self) -> str:
        return f"0x{self.platform_id:04X}"


@dataclass
class ExecutionResult:
    ok: bool
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: float
    error_kind: CliErrorKind = CliErrorKind.NONE
    user_message: str = ""
    packets_tx: list[str] = field(default_factory=list)
    packets_rx: list[str] = field(default_factory=list)
    dry_run: bool = False
    simulated: bool = False

    @property
    def formatted_command(self) -> str:
        parts = []
        for token in self.argv:
            if not token or any(ch.isspace() or ch in "\"'$" for ch in token):
                parts.append(repr(token))
            else:
                parts.append(token)
        return " ".join(parts)


@dataclass
class ServiceUnitStatus:
    name: str
    description: str
    load_state: str = "not-found"
    active_state: str = "inactive"
    sub_state: str = "dead"
    unit_file_state: str = "not-found"
    installed: bool = False

    @property
    def is_active(self) -> bool:
        return self.active_state == "active"

    @property
    def is_enabled(self) -> bool:
        return self.unit_file_state in ("enabled", "enabled-runtime", "static")


@dataclass
class DiagnosticReport:
    connection_state: ConnectionState
    status_message: str
    executable_path: str | None = None
    using_bundled_script: bool = False
    device_info: DeviceInfo | None = None
    selected_device_override: str | None = None
    detected_hidraw_nodes: list[HidrawDeviceNode] = field(default_factory=list)
    udev_rule_installed: bool = False
    hwdb_rule_installed: bool = False
    config_file_exists: bool = False
    config_file_args: str | None = None
    hotkey_daemon_installed: bool = False
    hotkey_dim_levels: tuple[int, ...] = (0, 50, 100)
    internal_kbd_event_node: str | None = None
    user_in_plugdev: bool = False
    pkexec_available: bool = False
    remediation_hints: list[str] = field(default_factory=list)
