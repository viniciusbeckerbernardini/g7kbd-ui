# SPDX-License-Identifier: AGPL-3.0-or-later
"""Application entrypoint for `g7kbd-ui` (`python3 -m g7kbd_ui`)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from g7kbd_ui import __app_name__, __desktop_id__, __display_name__, __version__
from g7kbd_ui.core.controller import AppController
from g7kbd_ui.ui.main_window import MainWindow
from g7kbd_ui.ui.theme import apply_dark_hardware_theme


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=__app_name__,
        description="Interface gráfica completa para controle RGB de teclados Dell G-Series (g7kbd).",
    )
    p.add_argument(
        "--version",
        action="version",
        version=f"{__app_name__} {__version__}",
    )
    p.add_argument(
        "-d",
        "--device",
        default=None,
        help="Caminho manual do dispositivo /dev/hidrawN (padrão: autodetectar).",
    )
    p.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Ativa modo verbose (-v) exibindo pacotes HID enviados/recebidos.",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Ativa modo --dry-run (imprime pacotes sem enviar ao hardware).",
    )
    p.add_argument(
        "--dev-mock",
        action="store_true",
        help="Modo de desenvolvimento para testar a interface sem controlador físico conectado.",
    )
    return p


def _resolve_app_icon() -> QIcon | None:
    repo_svg = Path(__file__).resolve().parents[1] / "data" / "g7kbd-ui.svg"
    candidates = [
        repo_svg,
        Path("/usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg"),
        Path("/usr/local/share/icons/hicolor/scalable/apps/g7kbd-ui.svg"),
    ]
    for path in candidates:
        if path.is_file():
            return QIcon(str(path))
    return None


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    # Allow standard Qt CLI flags to pass through if needed
    args, qt_extra = parser.parse_known_args(argv)

    env_mock = os.environ.get("G7KBD_UI_DEV_MOCK") == "1"

    app = QApplication([sys.argv[0], *qt_extra])
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(__display_name__)
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(__desktop_id__)

    apply_dark_hardware_theme(app)

    icon = _resolve_app_icon()
    if icon is not None:
        app.setWindowIcon(icon)

    controller = AppController(
        device_override=args.device,
        verbose=args.verbose,
        dry_run=args.dry_run,
        dev_mock_mode=bool(args.dev_mock or env_mock),
    )

    win = MainWindow(controller)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
