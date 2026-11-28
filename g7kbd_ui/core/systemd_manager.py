# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linux / OS / systemd integration, Fn+F10 hotkey inspection, and PolicyKit elevation."""

from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from g7kbd_ui.core.logger import AppLogManager
from g7kbd_ui.i18n import tr
from g7kbd_ui.models.constants import DEFAULT_HOTKEY_DIM_LEVELS, SYSTEMD_UNITS
from g7kbd_ui.models.device import CliErrorKind, ExecutionResult, ServiceUnitStatus

UNIT_DESCRIPTIONS: dict[str, str] = {
    "g7kbd.service": "Applies keyboard lighting (/etc/g7kbd.conf) at boot.",
    "g7kbd-resume.service": "Reapplies /etc/g7kbd.conf lighting after suspend/hibernate.",
    "g7kbd-hotkey.service": "Daemon listening for Fn+F10 and cycling brightness levels.",
}

DIM_LEVELS_EXTRACT_RE = re.compile(r"^DIM_LEVELS\s*=\s*(\([^\n]*\))", re.MULTILINE)


class SystemdManager:
    """Inspects systemd services, udev/hwdb installation, Fn+F10 daemon, and runs pkexec actions."""

    def __init__(self, logger: AppLogManager | None = None) -> None:
        self.logger = logger or AppLogManager()

    @staticmethod
    def pkexec_path() -> str | None:
        return shutil.which("pkexec")

    @staticmethod
    def resolve_helper_argv() -> list[str]:
        installed_candidates = [
            Path("/usr/libexec/g7kbd-ui-pkexec-helper"),
            Path("/usr/lib/g7kbd-ui/g7kbd-ui-pkexec-helper"),
            Path("/usr/local/libexec/g7kbd-ui-pkexec-helper"),
        ]
        for cand in installed_candidates:
            if cand.is_file() and os.access(cand, os.X_OK):
                return [str(cand)]

        if getattr(sys, "frozen", False):
            appimage = os.environ.get("APPIMAGE")
            if appimage and Path(appimage).is_file():
                return [os.path.abspath(appimage), "--appimage-extract-and-run", "--internal-pkexec-helper"]
            return [os.path.abspath(sys.executable), "--internal-pkexec-helper"]

        local_helper = Path(__file__).resolve().parents[1] / "helpers" / "pkexec_helper.py"
        return [sys.executable, str(local_helper)]

    @staticmethod
    def udev_rule_installed() -> bool:
        return any(
            Path(p).is_file()
            for p in (
                "/etc/udev/rules.d/60-dellg7-keyboard-lights.rules",
                "/lib/udev/rules.d/60-dellg7-keyboard-lights.rules",
                "/usr/lib/udev/rules.d/60-dellg7-keyboard-lights.rules",
            )
        )

    @staticmethod
    def hwdb_rule_installed() -> bool:
        return any(
            Path(p).is_file()
            for p in (
                "/etc/udev/hwdb.d/61-g7kbd-hotkey.hwdb",
                "/lib/udev/hwdb.d/61-g7kbd-hotkey.hwdb",
                "/usr/lib/udev/hwdb.d/61-g7kbd-hotkey.hwdb",
            )
        )

    @staticmethod
    def find_hotkey_daemon_path() -> Path | None:
        for p in (
            Path("/usr/local/bin/g7kbd-hotkeyd"),
            Path("/usr/bin/g7kbd-hotkeyd"),
            Path("/usr/libexec/g7kbd-hotkeyd"),
        ):
            if p.is_file():
                return p
        return None

    def read_hotkey_dim_levels(self) -> tuple[int, ...]:
        """Read `DIM_LEVELS = (...)` from the installed hotkey daemon or local/bundled copy."""
        target = self.find_hotkey_daemon_path()
        if target is None:
            meipass = getattr(sys, "_MEIPASS", None)
            candidates = []
            if meipass:
                candidates.append(Path(meipass) / "g7kbd-hotkeyd.py")
            candidates.append(Path(__file__).resolve().parents[2] / "g7kbd-hotkeyd.py")
            for cand in candidates:
                if cand.is_file():
                    target = cand
                    break
        if target is None:
            return DEFAULT_HOTKEY_DIM_LEVELS

        try:
            text = target.read_text(encoding="utf-8")
            m = DIM_LEVELS_EXTRACT_RE.search(text)
            if not m:
                return DEFAULT_HOTKEY_DIM_LEVELS
            parsed = ast.literal_eval(m.group(1))
            if isinstance(parsed, (tuple, list)) and len(parsed) >= 2:
                vals = tuple(max(0, min(100, int(x))) for x in parsed)
                return vals
        except Exception:
            pass
        return DEFAULT_HOTKEY_DIM_LEVELS

    @staticmethod
    def detect_internal_keyboard_event() -> str | None:
        proc_path = Path("/proc/bus/input/devices")
        if not proc_path.is_file():
            return None
        try:
            name = None
            for line in proc_path.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("N: Name="):
                    name = line.split("=", 1)[1].strip().strip('"')
                elif line.startswith("H: Handlers=") and name == "AT Translated Set 2 keyboard":
                    for handler in line.split("=", 1)[1].split():
                        if handler.startswith("event"):
                            return f"/dev/input/{handler}"
        except OSError:
            return None
        return None

    def query_unit_status(self, unit_name: str) -> ServiceUnitStatus:
        default_desc = tr(UNIT_DESCRIPTIONS.get(unit_name, unit_name))
        systemctl = shutil.which("systemctl")
        if not systemctl:
            return ServiceUnitStatus(name=unit_name, description=default_desc)

        try:
            proc = subprocess.run(
                [
                    systemctl,
                    "show",
                    unit_name,
                    "--no-pager",
                    "--property=LoadState,ActiveState,SubState,UnitFileState,Description",
                ],
                capture_output=True,
                text=True,
                timeout=5.0,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return ServiceUnitStatus(name=unit_name, description=default_desc)

        props: dict[str, str] = {}
        for line in (proc.stdout or "").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                props[k.strip()] = v.strip()

        load_state = props.get("LoadState", "not-found")
        unit_file_state = props.get("UnitFileState", "not-found")
        installed = load_state == "loaded" or any(
            Path(base, unit_name).is_file()
            for base in ("/etc/systemd/system", "/lib/systemd/system", "/usr/lib/systemd/system")
        )
        return ServiceUnitStatus(
            name=unit_name,
            description=props.get("Description") or default_desc,
            load_state=load_state,
            active_state=props.get("ActiveState", "inactive"),
            sub_state=props.get("SubState", "dead"),
            unit_file_state=unit_file_state or "disabled",
            installed=installed,
        )

    def query_all_units(self) -> list[ServiceUnitStatus]:
        return [self.query_unit_status(u) for u in SYSTEMD_UNITS]

    def build_pkexec_argv(self, helper_args: list[str]) -> list[str]:
        pkexec = self.pkexec_path() or "pkexec"
        return [pkexec, *self.resolve_helper_argv(), *helper_args]

    def run_privileged(self, helper_args: list[str], timeout_s: float = 60.0) -> ExecutionResult:
        """Execute `pkexec g7kbd-ui-pkexec-helper <helper_args>` safely without shell."""
        pkexec = self.pkexec_path()
        argv = self.build_pkexec_argv(helper_args)
        if not pkexec:
            msg = tr(
                "PolicyKit ('pkexec') is not available in this environment. Install polkit/pkexec to elevate privileges safely."
            )
            self.logger.error("Polkit", msg)
            return ExecutionResult(
                ok=False,
                argv=argv,
                returncode=127,
                stdout="",
                stderr=msg,
                duration_ms=0.0,
                error_kind=CliErrorKind.PRIVILEGE_FAILED,
                user_message=msg,
            )

        self.logger.cmd("Polkit", f"Requesting PolicyKit elevation: {' '.join(argv)}")
        t0 = time.monotonic()
        try:
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            dt = (time.monotonic() - t0) * 1000.0
            msg = tr("Timed out waiting for PolicyKit authorization or administrative task completion.")
            self.logger.error("Polkit", msg)
            return ExecutionResult(
                ok=False,
                argv=argv,
                returncode=124,
                stdout="",
                stderr=msg,
                duration_ms=dt,
                error_kind=CliErrorKind.TIMEOUT,
                user_message=msg,
            )

        dt = (time.monotonic() - t0) * 1000.0
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        if proc.returncode == 0:
            msg = tr("Administrative operation completed successfully.")
            self.logger.info("Polkit", msg)
            return ExecutionResult(
                ok=True,
                argv=argv,
                returncode=0,
                stdout=stdout,
                stderr=stderr,
                duration_ms=dt,
                user_message=msg,
            )

        if proc.returncode == 126 or "dismissed" in stderr.lower():
            msg = tr("Administrative authorization cancelled by user.")
            self.logger.warn("Polkit", msg)
            return ExecutionResult(
                ok=False,
                argv=argv,
                returncode=proc.returncode,
                stdout=stdout,
                stderr=stderr,
                duration_ms=dt,
                error_kind=CliErrorKind.PRIVILEGE_CANCELLED,
                user_message=msg,
            )

        msg = (
            stderr.strip()
            or stdout.strip()
            or tr("Privileged operation failed (exit code {code}).", code=proc.returncode)
        )
        self.logger.error("Polkit", msg)
        return ExecutionResult(
            ok=False,
            argv=argv,
            returncode=proc.returncode,
            stdout=stdout,
            stderr=stderr,
            duration_ms=dt,
            error_kind=CliErrorKind.PRIVILEGE_FAILED,
            user_message=msg,
        )

    def control_service(self, unit_name: str, action: str) -> ExecutionResult:
        return self.run_privileged(["service", action, unit_name])

    def update_hotkey_dim_levels(
        self,
        dim_levels: list[int] | tuple[int, ...],
        restart_service: bool = True,
    ) -> ExecutionResult:
        if len(dim_levels) < 2 or len(dim_levels) > 8:
            raise ValueError("Configure between 2 and 8 steps for the Fn+F10 cycle.")
        for val in dim_levels:
            if not (0 <= int(val) <= 100):
                raise ValueError(f"Dim value out of range 0..100: {val}")

        daemon_path = self.find_hotkey_daemon_path() or Path("/usr/local/bin/g7kbd-hotkeyd")
        csv_str = ",".join(str(int(v)) for v in dim_levels)
        helper_args = [
            "set-hotkey-levels",
            "--daemon-path",
            str(daemon_path),
            "--levels",
            csv_str,
        ]
        if restart_service:
            helper_args.append("--restart")
        return self.run_privileged(helper_args)

    def reload_udev_rules(self) -> ExecutionResult:
        return self.run_privileged(["reload-udev"])
