#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build a self-contained single-file Linux ELF executable (dist/g7kbd-ui-linux-<arch>)
# Works across Debian, Ubuntu, Fedora, Arch, openSUSE, Mint, Pop!_OS, etc. without Python/PyQt6 installed.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ARCH="$(uname -m)"
OUT_DIR="$ROOT_DIR/dist"
BUILD_WORK="$ROOT_DIR/build/pyinstaller"
SPEC_FILE="$ROOT_DIR/packaging/pyinstaller/g7kbd-ui.spec"
OUT_BIN="$OUT_DIR/g7kbd-ui-linux-${ARCH}"

mkdir -p "$OUT_DIR" "$BUILD_WORK"

PYINSTALLER_CMD=""

if [[ -n "${PYINSTALLER_BIN:-}" && -x "${PYINSTALLER_BIN}" ]]; then
    PYINSTALLER_CMD="$PYINSTALLER_BIN"
elif [[ -x "$ROOT_DIR/.venv/bin/pyinstaller" ]]; then
    PYINSTALLER_CMD="$ROOT_DIR/.venv/bin/pyinstaller"
elif [[ -x "$ROOT_DIR/.venv-build/bin/pyinstaller" ]]; then
    PYINSTALLER_CMD="$ROOT_DIR/.venv-build/bin/pyinstaller"
elif command -v pyinstaller >/dev/null 2>&1; then
    PYINSTALLER_CMD="$(command -v pyinstaller)"
else
    echo "PyInstaller não encontrado localmente; preparando ambiente isolado de build (.venv-build)..."
    if command -v uv >/dev/null 2>&1; then
        uv venv "$ROOT_DIR/.venv-build"
        uv pip install --python "$ROOT_DIR/.venv-build/bin/python" "PyQt6>=6.4" "pyinstaller>=6.0"
        PYINSTALLER_CMD="$ROOT_DIR/.venv-build/bin/pyinstaller"
    elif python3 -m venv "$ROOT_DIR/.venv-build" 2>/dev/null; then
        "$ROOT_DIR/.venv-build/bin/pip" install --upgrade pip
        "$ROOT_DIR/.venv-build/bin/pip" install "PyQt6>=6.4" "pyinstaller>=6.0"
        PYINSTALLER_CMD="$ROOT_DIR/.venv-build/bin/pyinstaller"
    else
        echo "Erro: não foi possível criar virtualenv para o PyInstaller." >&2
        echo "Instale python3-venv + pip (ex.: sudo apt install python3-venv python3-pip) ou uv." >&2
        exit 1
    fi
fi

echo "Compilando executável Linux standalone (arquitetura: ${ARCH})..."
"$PYINSTALLER_CMD" \
    --noconfirm \
    --clean \
    --distpath "$OUT_DIR" \
    --workpath "$BUILD_WORK" \
    "$SPEC_FILE"

chmod 755 "$OUT_BIN"
SIZE_HUMAN="$(du -h "$OUT_BIN" | awk '{print $1}')"
echo "Executável standalone gerado com sucesso: $OUT_BIN ($SIZE_HUMAN)"
