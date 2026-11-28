#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Minimal, strictly-validated privileged helper invoked via PolicyKit (`pkexec`).

Never executes shell commands or arbitrary strings. Every subcommand validates its inputs
against strict allowlists before touching `/etc/g7kbd.conf`, `/usr/local/bin/g7kbd-hotkeyd`,
udev rules, or `systemctl`.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ALLOWED_SERVICES = frozenset(
    {
        "g7kbd.service",
        "g7kbd-resume.service",
        "g7kbd-hotkey.service",
    }
)
ALLOWED_SERVICE_ACTIONS = frozenset({"start", "stop", "restart", "enable", "disable"})

# Safe characters allowed inside ARGS="..." in /etc/g7kbd.conf
SAFE_ARGS_RE = re.compile(r"^[A-Za-z0-9_:=+,\-. ]{1,512}$")
FORBIDDEN_ARGS_TOKENS = ("--save", "--slot", "raw")

DIM_LEVELS_LINE_RE = re.compile(r"^DIM_LEVELS\s*=\s*\([^\n]*\)", re.MULTILINE)


def _validate_conf_args(args_value: str) -> str:
    cleaned = " ".join(args_value.strip().split())
    if not cleaned or not SAFE_ARGS_RE.fullmatch(cleaned):
        raise ValueError(f"Valor inválido para ARGS em /etc/g7kbd.conf: {args_value!r}")
    tokens = cleaned.split()
    for tok in tokens:
        if tok in FORBIDDEN_ARGS_TOKENS:
            raise ValueError(
                f"O argumento {tok!r} não é permitido em /etc/g7kbd.conf (evita gravações em flash no boot)."
            )
    return cleaned


def cmd_write_conf(conf_path: Path, args_value: str, restart_service: bool) -> int:
    cleaned = _validate_conf_args(args_value)
    content = (
        "# /etc/g7kbd.conf — keyboard backlight applied at boot and after resume.\n"
        "# Managed by g7kbd-ui (compatible with g7kbd.service).\n"
        f'ARGS="{cleaned}"\n'
    )
    conf_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = conf_path.with_suffix(".conf.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.chmod(tmp, 0o644)
    tmp.replace(conf_path)

    if restart_service:
        proc = subprocess.run(
            ["systemctl", "restart", "g7kbd.service"],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr or proc.stdout or "Falha ao reiniciar g7kbd.service\n")
            return proc.returncode
    return 0


def cmd_service_action(unit: str, action: str) -> int:
    if unit not in ALLOWED_SERVICES:
        raise ValueError(f"Serviço não permitido: {unit!r}")
    if action not in ALLOWED_SERVICE_ACTIONS:
        raise ValueError(f"Ação não permitida: {action!r}")

    proc = subprocess.run(
        ["systemctl", action, unit],
        capture_output=True,
        text=True,
        timeout=25,
        check=False,
    )
    if proc.stdout:
        sys.stdout.write(proc.stdout)
    if proc.stderr:
        sys.stderr.write(proc.stderr)
    return proc.returncode


def _parse_dim_levels(levels_csv: str) -> tuple[int, ...]:
    parts = [p.strip() for p in levels_csv.split(",") if p.strip()]
    if len(parts) < 2 or len(parts) > 8:
        raise ValueError("Informe entre 2 e 8 níveis de brilho/dim separados por vírgula.")
    levels: list[int] = []
    for p in parts:
        val = int(p)
        if not (0 <= val <= 100):
            raise ValueError(f"Nível de dim fora do intervalo 0..100: {val}")
        levels.append(val)
    return tuple(levels)


def cmd_set_hotkey_levels(daemon_path: Path, levels_csv: str, restart_service: bool) -> int:
    levels = _parse_dim_levels(levels_csv)
    if not daemon_path.is_file():
        sys.stderr.write(f"Daemon Fn+F10 não encontrado em {daemon_path}\n")
        return 1

    original = daemon_path.read_text(encoding="utf-8")
    tuple_literal = "(" + ", ".join(str(v) for v in levels) + ")"
    replacement = f"DIM_LEVELS = {tuple_literal}"
    updated, count = DIM_LEVELS_LINE_RE.subn(replacement, original, count=1)
    if count == 0:
        sys.stderr.write(f"Constante DIM_LEVELS não encontrada em {daemon_path}\n")
        return 1

    st = daemon_path.stat()
    tmp = daemon_path.with_name(daemon_path.name + ".tmp")
    tmp.write_text(updated, encoding="utf-8")
    os.chmod(tmp, st.st_mode & 0o777)
    tmp.replace(daemon_path)

    if restart_service:
        proc = subprocess.run(
            ["systemctl", "restart", "g7kbd-hotkey.service"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr or proc.stdout or "Falha ao reiniciar g7kbd-hotkey.service\n")
            return proc.returncode
    return 0


def cmd_reload_udev() -> int:
    for cmd in (["udevadm", "control", "--reload-rules"], ["udevadm", "trigger"]):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr or proc.stdout)
            return proc.returncode
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="g7kbd-ui-pkexec-helper")
    sub = p.add_subparsers(dest="subcmd", required=True)

    sp_conf = sub.add_parser("write-conf")
    sp_conf.add_argument("--path", default="/etc/g7kbd.conf")
    sp_conf.add_argument("--args", required=True)
    sp_conf.add_argument("--restart", action="store_true")

    sp_svc = sub.add_parser("service")
    sp_svc.add_argument("action", choices=sorted(ALLOWED_SERVICE_ACTIONS))
    sp_svc.add_argument("unit", choices=sorted(ALLOWED_SERVICES))

    sp_hk = sub.add_parser("set-hotkey-levels")
    sp_hk.add_argument("--daemon-path", default="/usr/local/bin/g7kbd-hotkeyd")
    sp_hk.add_argument("--levels", required=True, help="Comma-separated dim values 0..100, e.g. 0,50,100")
    sp_hk.add_argument("--restart", action="store_true")

    sub.add_parser("reload-udev")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        ns = parser.parse_args(argv)
        if ns.subcmd == "write-conf":
            conf_target = Path(ns.path).resolve()
            if conf_target != Path("/etc/g7kbd.conf") and os.environ.get("G7KBD_UI_TEST_ALLOW_CUSTOM_PATHS") != "1":
                raise ValueError("Caminho de configuração não permitido fora de /etc/g7kbd.conf.")
            return cmd_write_conf(conf_target, ns.args, ns.restart)
        if ns.subcmd == "service":
            return cmd_service_action(ns.unit, ns.action)
        if ns.subcmd == "set-hotkey-levels":
            daemon_target = Path(ns.daemon_path).resolve()
            allowed_daemons = {
                Path("/usr/local/bin/g7kbd-hotkeyd"),
                Path("/usr/bin/g7kbd-hotkeyd"),
                Path("/usr/libexec/g7kbd-hotkeyd"),
            }
            if (
                daemon_target not in allowed_daemons
                and os.environ.get("G7KBD_UI_TEST_ALLOW_CUSTOM_PATHS") != "1"
            ):
                raise ValueError(f"Caminho de daemon não permitido: {daemon_target}")
            return cmd_set_hotkey_levels(daemon_target, ns.levels, ns.restart)
        if ns.subcmd == "reload-udev":
            return cmd_reload_udev()
    except ValueError as exc:
        sys.stderr.write(f"Erro de validação: {exc}\n")
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
