# -*- mode: python ; coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0-or-later
"""PyInstaller spec for building a single-file standalone Linux executable of g7kbd-ui."""

from pathlib import Path
import platform

REPO_ROOT = Path(SPECPATH).resolve().parents[1]
ARCH = platform.machine() or "x86_64"
BINARY_NAME = f"g7kbd-ui-linux-{ARCH}"

datas = [
    (str(REPO_ROOT / "g7kbd.py"), "."),
    (str(REPO_ROOT / "g7kbd-hotkeyd.py"), "."),
    (str(REPO_ROOT / "data" / "g7kbd-ui.svg"), "data"),
    (str(REPO_ROOT / "LICENSE"), "."),
]

hiddenimports = [
    "PyQt6.sip",
    "PyQt6.QtCore",
    "PyQt6.QtGui",
    "PyQt6.QtWidgets",
    "PyQt6.QtSvg",
    "g7kbd_ui.helpers.pkexec_helper",
    "g7kbd_ui.i18n",
    "g7kbd_ui.i18n.pt_br",
    "g7kbd_ui.i18n.es",
    "fcntl",
    "ctypes",
    "termios",
]

excludes = [
    "tkinter",
    "pytest",
    "_pytest",
    "PyQt6.QtQml",
    "PyQt6.QtQuick",
    "PyQt6.QtWebEngineCore",
    "PyQt6.QtWebEngineWidgets",
    "PyQt6.QtMultimedia",
    "PyQt6.QtBluetooth",
    "PyQt6.QtNetwork",
    "PyQt6.QtSql",
    "PyQt6.QtTest",
    "PyQt6.QtPdf",
    "PyQt6.QtDesigner",
]

a = Analysis(
    [str(REPO_ROOT / "g7kbd_ui" / "__main__.py")],
    pathex=[str(REPO_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=BINARY_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
