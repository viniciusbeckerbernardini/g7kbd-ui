# SPDX-License-Identifier: AGPL-3.0-or-later
"""Application entrypoint for `g7kbd-ui` (`python3 -m g7kbd_ui`)."""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path

from g7kbd_ui import __app_name__, __desktop_id__, __display_name__, __version__


def _bundle_root() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parents[1]


def _run_internal_g7kbd_cli(cli_args: list[str]) -> int:
    """Execute bundled `g7kbd.py` without spawning Qt or requiring system Python."""
    candidates = [
        _bundle_root() / "g7kbd.py",
        Path(__file__).resolve().parents[1] / "g7kbd.py",
        Path("/usr/share/g7kbd-ui/g7kbd.py"),
        Path("/usr/lib/g7kbd-ui/g7kbd.py"),
    ]
    for script in candidates:
        if script.is_file():
            spec = importlib.util.spec_from_file_location("g7kbd_bundled", script)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                try:
                    rc = mod.main(cli_args)
                    return int(rc) if rc is not None else 0
                except SystemExit as exc:
                    return int(exc.code) if isinstance(exc.code, int) else (1 if exc.code else 0)
    print("g7kbd-ui: bundled g7kbd.py not found", file=sys.stderr)
    return 127


def _run_internal_pkexec_helper(helper_args: list[str]) -> int:
    """Execute PolicyKit privileged helper directly without importing PyQt6."""
    from g7kbd_ui.helpers.pkexec_helper import main as helper_main

    return int(helper_main(helper_args))


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=__app_name__,
        description="Complete desktop GUI for Dell G-Series 4-zone RGB keyboards (g7kbd).",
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
        help="Manual /dev/hidrawN device path (default: auto-detect).",
    )
    p.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose mode (-v) printing sent and received HID packets.",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Enable --dry-run mode (build and print packets without writing to USB hardware).",
    )
    p.add_argument(
        "--dev-mock",
        action="store_true",
        help="Development simulation mode to test the full UI without physical hardware connected.",
    )
    p.add_argument(
        "--lang",
        choices=["auto", "en", "pt_BR", "es"],
        default=None,
        help="Override interface language for this session (auto, en, pt_BR, es).",
    )
    return p


def _resolve_app_icon():
    from PyQt6.QtGui import QIcon

    candidates: list[Path] = [
        _bundle_root() / "data" / "g7kbd-ui.svg",
        Path(__file__).resolve().parents[1] / "data" / "g7kbd-ui.svg",
    ]
    appdir = os.environ.get("APPDIR")
    if appdir:
        candidates.append(Path(appdir) / "usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg")
    candidates.extend(
        [
            Path("/usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg"),
            Path("/usr/local/share/icons/hicolor/scalable/apps/g7kbd-ui.svg"),
        ]
    )
    for path in candidates:
        if path.is_file():
            return QIcon(str(path))
    return None


def main(argv: list[str] | None = None) -> int:
    effective_argv = list(sys.argv[1:] if argv is None else argv)
    if effective_argv and effective_argv[0] == "--internal-g7kbd-cli":
        return _run_internal_g7kbd_cli(effective_argv[1:])
    if effective_argv and effective_argv[0] == "--internal-pkexec-helper":
        return _run_internal_pkexec_helper(effective_argv[1:])

    parser = build_arg_parser()
    # Allow standard Qt CLI flags to pass through if needed
    args, qt_extra = parser.parse_known_args(effective_argv)

    if args.lang:
        from g7kbd_ui.i18n import get_i18n

        get_i18n().set_runtime_override(args.lang)

    from PyQt6.QtWidgets import QApplication

    from g7kbd_ui.core.controller import AppController
    from g7kbd_ui.ui.main_window import MainWindow
    from g7kbd_ui.ui.theme import apply_dark_hardware_theme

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
