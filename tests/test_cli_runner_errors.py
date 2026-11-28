# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for G7KbdRunner error classification, hardware absence honesty, timeouts, and dry-run/dev-mock."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

from g7kbd_ui.core.cli_runner import G7KbdRunner
from g7kbd_ui.core.device_manager import DeviceManager
from g7kbd_ui.models.device import CliErrorKind, ConnectionState


def test_missing_executable_handled_cleanly(tmp_path: Path) -> None:
    runner = G7KbdRunner(custom_executable=str(tmp_path / "nonexistent-g7kbd"))
    res = runner.run_args(["status"])
    assert res.ok is False
    assert res.error_kind == CliErrorKind.EXECUTABLE_NOT_FOUND


def test_no_hardware_never_fakes_success_when_mock_disabled() -> None:
    """Requirement 8: Never simulate success of real operations when hardware is unavailable."""
    runner = G7KbdRunner(dev_mock_mode=False, dry_run=False)
    fake_proc = subprocess.CompletedProcess(
        args=["g7kbd", "status"],
        returncode=1,
        stdout="",
        stderr="AW-ELC controller (187c:0550/0551) not found — this tool needs a Dell G-series/Alienware laptop.\n",
    )
    with patch("subprocess.run", return_value=fake_proc):
        dm = DeviceManager(runner)
        state, info, res = dm.refresh_status()

    assert res.ok is False
    assert res.simulated is False
    assert res.error_kind == CliErrorKind.DEVICE_NOT_FOUND
    assert state == ConnectionState.DISCONNECTED
    assert info is None


def test_permission_denied_usb_and_timeout_classifications() -> None:
    runner = G7KbdRunner()

    kind, _ = runner.classify_error(1, "", "Permission denied opening /dev/hidraw4.")
    assert kind == CliErrorKind.PERMISSION_DENIED

    kind, _ = runner.classify_error(1, "", "OSError: [Errno 5] Input/output error (ioctl)")
    assert kind == CliErrorKind.USB_COMMUNICATION_ERROR

    kind, _ = runner.classify_error(2, "", "usage: g7kbd ...\ng7kbd set: error: invalid choice")
    assert kind == CliErrorKind.INVALID_ARGUMENT

    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["g7kbd"], timeout=1.0)):
        res = runner.run_args(["reset"], timeout_s=1.0)
    assert res.ok is False
    assert res.error_kind == CliErrorKind.TIMEOUT


def test_explicit_dev_mock_mode_executes_real_g7kbd_dry_run_and_flags_simulated() -> None:
    runner = G7KbdRunner(dev_mock_mode=True)
    dm = DeviceManager(runner)
    state, info, res = dm.refresh_status()

    assert res.ok is True
    assert res.simulated is True
    assert res.dry_run is True
    assert state == ConnectionState.MOCK_DEV_MODE
    assert info is not None and info.is_simulated is True
    assert len(res.packets_tx) >= 3  # Real packet bytes printed by g7kbd.py -v --dry-run!
