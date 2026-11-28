#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build a portable Linux AppImage for g7kbd-ui (G7 RGB Command Center)
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

VERSION="$(python3 -c "import tomllib, pathlib; print(tomllib.loads(pathlib.Path('pyproject.toml').read_text())['project']['version'])")"
ARCH="$(uname -m)"
STANDALONE_BIN="$ROOT_DIR/dist/g7kbd-ui-linux-${ARCH}"
APPDIR="$ROOT_DIR/build/AppDir"
OUT_APPIMAGE="$ROOT_DIR/dist/G7_RGB_Command_Center-${VERSION}-${ARCH}.AppImage"

if [[ ! -x "$STANDALONE_BIN" ]]; then
    "$ROOT_DIR/scripts/build-binary.sh"
fi

rm -rf "$APPDIR"
mkdir -p \
    "$APPDIR/usr/bin" \
    "$APPDIR/usr/share/applications" \
    "$APPDIR/usr/share/icons/hicolor/scalable/apps" \
    "$APPDIR/usr/share/metainfo"

install -m 755 "$STANDALONE_BIN" "$APPDIR/usr/bin/g7kbd-ui"
install -m 755 "$ROOT_DIR/g7kbd.py" "$APPDIR/usr/bin/g7kbd"
install -m 755 "$ROOT_DIR/g7kbd-hotkeyd.py" "$APPDIR/usr/bin/g7kbd-hotkeyd"
install -m 755 "$ROOT_DIR/packaging/appimage/AppRun" "$APPDIR/AppRun"

install -m 644 "$ROOT_DIR/data/g7kbd-ui.desktop" "$APPDIR/g7kbd-ui.desktop"
install -m 644 "$ROOT_DIR/data/g7kbd-ui.desktop" "$APPDIR/usr/share/applications/g7kbd-ui.desktop"
install -m 644 "$ROOT_DIR/data/g7kbd-ui.svg" "$APPDIR/g7kbd-ui.svg"
install -m 644 "$ROOT_DIR/data/g7kbd-ui.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg"

# Render 256x256 PNG for .DirIcon thumbnail support in Dolphin/Nautilus and strict appimagetool compliance
PNG_PYTHON="python3"
if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PNG_PYTHON="$ROOT_DIR/.venv/bin/python"
elif [[ -x "$ROOT_DIR/.venv-build/bin/python" ]]; then
    PNG_PYTHON="$ROOT_DIR/.venv-build/bin/python"
fi

if command -v rsvg-convert >/dev/null 2>&1; then
    rsvg-convert -w 256 -h 256 "$ROOT_DIR/data/g7kbd-ui.svg" -o "$APPDIR/g7kbd-ui.png"
else
    QT_QPA_PLATFORM=offscreen "$PNG_PYTHON" - "$ROOT_DIR/data/g7kbd-ui.svg" "$APPDIR/g7kbd-ui.png" <<'PY'
import sys
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

app = QGuiApplication([])
renderer = QSvgRenderer(sys.argv[1])
img = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
img.fill(Qt.GlobalColor.transparent)
painter = QPainter(img)
renderer.render(painter)
painter.end()
img.save(sys.argv[2], "PNG")
PY
fi

if [[ -f "$APPDIR/g7kbd-ui.png" ]]; then
    mkdir -p "$APPDIR/usr/share/icons/hicolor/256x256/apps"
    install -m 644 "$APPDIR/g7kbd-ui.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/g7kbd-ui.png"
    ln -sf g7kbd-ui.png "$APPDIR/.DirIcon"
fi

install -m 644 "$ROOT_DIR/data/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml" \
    "$APPDIR/usr/share/metainfo/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml"

APPIMAGETOOL_CMD=""
if command -v appimagetool >/dev/null 2>&1; then
    APPIMAGETOOL_CMD="$(command -v appimagetool)"
else
    CACHE_TOOL="$ROOT_DIR/.cache/appimagetool/appimagetool-${ARCH}.AppImage"
    if [[ ! -x "$CACHE_TOOL" ]]; then
        mkdir -p "$(dirname "$CACHE_TOOL")"
        URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
        echo "Baixando appimagetool (${ARCH}) para empacotar o AppImage..."
        if command -v curl >/dev/null 2>&1; then
            curl -fsSL "$URL" -o "$CACHE_TOOL.tmp" && mv "$CACHE_TOOL.tmp" "$CACHE_TOOL" && chmod +x "$CACHE_TOOL" || rm -f "$CACHE_TOOL.tmp"
        elif command -v wget >/dev/null 2>&1; then
            wget -qO "$CACHE_TOOL.tmp" "$URL" && mv "$CACHE_TOOL.tmp" "$CACHE_TOOL" && chmod +x "$CACHE_TOOL" || rm -f "$CACHE_TOOL.tmp"
        fi
    fi
    if [[ -x "$CACHE_TOOL" ]]; then
        APPIMAGETOOL_CMD="$CACHE_TOOL"
    fi
fi

if [[ -z "$APPIMAGETOOL_CMD" ]]; then
    echo "Aviso: appimagetool indisponível (offline ou não instalado). AppDir preparado em: $APPDIR" >&2
    exit 2
fi

if [[ "$APPIMAGETOOL_CMD" == *.AppImage ]]; then
    ARCH="$ARCH" "$APPIMAGETOOL_CMD" --appimage-extract-and-run --no-appstream "$APPDIR" "$OUT_APPIMAGE"
else
    ARCH="$ARCH" "$APPIMAGETOOL_CMD" --no-appstream "$APPDIR" "$OUT_APPIMAGE"
fi

chmod 755 "$OUT_APPIMAGE"
SIZE_HUMAN="$(du -h "$OUT_APPIMAGE" | awk '{print $1}')"
echo "AppImage gerado com sucesso: $OUT_APPIMAGE ($SIZE_HUMAN)"
