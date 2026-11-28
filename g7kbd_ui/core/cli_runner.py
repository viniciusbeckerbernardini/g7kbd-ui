# SPDX-License-Identifier: AGPL-3.0-or-later
"""Safe subprocess runner and error classifier for the g7kbd CLI."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from g7kbd_ui.core.logger import AppLogManager
from g7kbd_ui.models.device import CliErrorKind, ExecutionResult


class G7KbdRunner:
    """Executes `g7kbd` via subprocess argv lists (never shell=True) with hardware mutex & error classification."""

    def __init__(
        self,
        logger: AppLogManager | None = None,
        custom_executable: str | None = None,
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
        dev_mock_mode: bool = False,
    ) -> None:
        self.logger = logger or AppLogManager()
        self.custom_executable = custom_executable
        self.device_override = device_override
        self.verbose = verbose
        self.dry_run = dry_run
        self.dev_mock_mode = dev_mock_mode
        self._io_lock = threading.Lock()

    def resolve_executable(self) -> tuple[list[str] | None, str | None, bool]:
        """Return `(prefix_argv, display_path, is_bundled_script)`.

        Prioritizes an installed `g7kbd` executable on the system (`/usr/local/bin/g7kbd`,
        `PATH`, `/usr/bin/g7kbd`) and falls back to the repository/packaged `g7kbd.py`.
        """
        if self.custom_executable:
            p = Path(self.custom_executable)
            if p.is_file():
                if os.access(p, os.X_OK):
                    return [str(p)], str(p), False
                return [sys.executable, str(p)], str(p), True
            return None, None, False

        candidates = [
            shutil.which("g7kbd"),
            "/usr/local/bin/g7kbd",
            "/usr/bin/g7kbd",
        ]
        for cand in candidates:
            if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
                return [cand], cand, False

        # In a frozen standalone executable (PyInstaller / AppImage), dispatch to bundled g7kbd.py directly
        if getattr(sys, "frozen", False):
            from g7kbd_ui.i18n import tr

            exe = os.path.abspath(sys.executable)
            return [exe, "--internal-g7kbd-cli"], f"{exe} ({tr('embedded g7kbd')})", True

        # Fallback to bundled/repository g7kbd.py
        repo_root = Path(__file__).resolve().parents[2]
        bundled_candidates = [
            repo_root / "g7kbd.py",
            Path("/usr/share/g7kbd-ui/g7kbd.py"),
            Path("/usr/local/share/g7kbd-ui/g7kbd.py"),
            Path("/usr/lib/g7kbd-ui/g7kbd.py"),
        ]
        for script in bundled_candidates:
            if script.is_file():
                return [sys.executable, str(script)], str(script), True

        return None, None, False

    @staticmethod
    def _extract_packets(stdout: str) -> tuple[list[str], list[str]]:
        tx: list[str] = []
        rx: list[str] = []
        for line in stdout.splitlines():
            stripped = line.strip()
            if stripped.startswith("> "):
                tx.append(stripped[2:].strip())
            elif stripped.startswith("< "):
                rx.append(stripped[2:].strip())
        return tx, rx

    @staticmethod
    def classify_error(returncode: int, stdout: str, stderr: str) -> tuple[CliErrorKind, str]:
        from g7kbd_ui.i18n import tr

        combined = f"{stderr}\n{stdout}".lower()

        if "not found — this tool needs" in combined or "controller (187c:0550/0551) not found" in combined:
            return (
                CliErrorKind.DEVICE_NOT_FOUND,
                tr("Alienware AW-ELC RGB controller (187c:0550/0551) not found over USB."),
            )
        if "permission denied" in combined or "errno 13" in combined:
            return (
                CliErrorKind.PERMISSION_DENIED,
                tr("Permission denied opening HID device (/dev/hidrawN). Check udev rules or plugdev group."),
            )
        if "filenotfounderror" in combined or "no such file or directory" in combined:
            return (
                CliErrorKind.DEVICE_NOT_FOUND,
                tr("Specified device node (/dev/hidrawN) does not exist."),
            )
        if any(tok in combined for tok in ("oserror", "eio", "enodev", "epipe", "etimedout", "ioctl")):
            return (
                CliErrorKind.USB_COMMUNICATION_ERROR,
                tr("USB/HID communication error with the AW-ELC controller. If frozen, try Reset Controller."),
            )
        if returncode == 2 or "usage: g7kbd" in combined or "g7kbd:" in combined:
            return (
                CliErrorKind.INVALID_ARGUMENT,
                tr("Command arguments or syntax rejected by g7kbd."),
            )
        return (
            CliErrorKind.CONTROLLER_ERROR,
            stderr.strip() or stdout.strip() or tr("g7kbd exited with error code {code}.", code=returncode),
        )

    def run_args(
        self,
        cli_args: list[str],
        timeout_s: float = 25.0,
    ) -> ExecutionResult:
        """Execute `g7kbd` with `cli_args` (built by `CommandBuilder`)."""
        from g7kbd_ui.i18n import tr

        prefix, _display_path, _bundled = self.resolve_executable()
        if prefix is None:
            msg = tr("Executable 'g7kbd' (or g7kbd.py) was not found on the system.")
            self.logger.error("CLI", msg)
            return ExecutionResult(
                ok=False,
                argv=["g7kbd", *cli_args],
                returncode=127,
                stdout="",
                stderr=msg,
                duration_ms=0.0,
                error_kind=CliErrorKind.EXECUTABLE_NOT_FOUND,
                user_message=msg,
            )

        effective_args = list(cli_args)
        is_simulated = False
        effective_dry_run = "--dry-run" in effective_args or self.dry_run

        # In explicit Dev Mock Mode, force --dry-run and -v so g7kbd validates and emits real packets
        # without requiring physical USB hardware, while marking simulated=True!
        if self.dev_mock_mode:
            is_simulated = True
            effective_dry_run = True
            inject_flags: list[str] = []
            if "-v" not in effective_args and "--verbose" not in effective_args:
                inject_flags.append("-v")
            if "--dry-run" not in effective_args:
                inject_flags.append("--dry-run")
            effective_args = inject_flags + effective_args

        # Handle mock `status` cleanly while still invoking g7kbd --dry-run status to verify CLI execution
        full_argv = [*prefix, *effective_args]
        self.logger.cmd("CLI", f"Executing: {' '.join(full_argv)}")

        t0 = time.monotonic()
        with self._io_lock:
            try:
                proc = subprocess.run(
                    full_argv,
                    capture_output=True,
                    text=True,
                    timeout=timeout_s,
                    check=False,
                )
            except FileNotFoundError as exc:
                dt = (time.monotonic() - t0) * 1000.0
                msg = tr("Failed to execute {exe}: file not found ({err}).", exe=full_argv[0], err=exc)
                self.logger.error("CLI", msg)
                return ExecutionResult(
                    ok=False,
                    argv=full_argv,
                    returncode=127,
                    stdout="",
                    stderr=str(exc),
                    duration_ms=dt,
                    error_kind=CliErrorKind.EXECUTABLE_NOT_FOUND,
                    user_message=msg,
                )
            except subprocess.TimeoutExpired as exc:
                dt = (time.monotonic() - t0) * 1000.0
                msg = tr(
                    "Timed out ({timeout}s) waiting for RGB controller response. If unresponsive, try 'Reset Controller'.",
                    timeout=f"{timeout_s:.0f}",
                )
                self.logger.error("CLI", msg)
                return ExecutionResult(
                    ok=False,
                    argv=full_argv,
                    returncode=124,
                    stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
                    stderr=(exc.stderr or "") if isinstance(exc.stderr, str) else "",
                    duration_ms=dt,
                    error_kind=CliErrorKind.TIMEOUT,
                    user_message=msg,
                )

        dt = (time.monotonic() - t0) * 1000.0
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        tx_packets, rx_packets = self._extract_packets(stdout)

        # Synthesize simulated status details in dev_mock_mode (clearly tagged simulated!)
        if is_simulated and proc.returncode == 0 and "status" in effective_args:
            tx_prefix = "\n".join(f"> {p}" for p in tx_packets)
            sim_status = (
                "device      : /dev/hidraw-mock\n"
                "firmware    : 1.0.11\n"
                "platform id : 0x0601\n"
                "zones       : 4\n"
                "animations  : 7 stored\n"
            )
            stdout = f"{tx_prefix}\n{sim_status}".strip() + "\n"

        if proc.returncode == 0:
            res = ExecutionResult(
                ok=True,
                argv=full_argv,
                returncode=0,
                stdout=stdout,
                stderr=stderr,
                duration_ms=dt,
                error_kind=CliErrorKind.NONE,
                user_message=(
                    tr("Executed in simulation/dry-run mode (no data sent to hardware).")
                    if (is_simulated or effective_dry_run)
                    else tr("Command applied successfully.")
                ),
                packets_tx=tx_packets,
                packets_rx=rx_packets,
                dry_run=effective_dry_run,
                simulated=is_simulated,
            )
            details = f"Duration: {dt:.1f} ms | TX packets: {len(tx_packets)}"
            if stdout.strip():
                details += f"\n{stdout.strip()}"
            self.logger.info("CLI", res.user_message, details=details)
            return res

        err_kind, user_msg = self.classify_error(proc.returncode, stdout, stderr)
        res = ExecutionResult(
            ok=False,
            argv=full_argv,
            returncode=proc.returncode,
            stdout=stdout,
            stderr=stderr,
            duration_ms=dt,
            error_kind=err_kind,
            user_message=user_msg,
            packets_tx=tx_packets,
            packets_rx=rx_packets,
            dry_run=effective_dry_run,
            simulated=is_simulated,
        )
        self.logger.error("CLI", user_msg, details=(stderr.strip() or stdout.strip()))
        return res
