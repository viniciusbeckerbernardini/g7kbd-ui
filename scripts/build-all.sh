#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build standalone executable, AppImage, universal tarball, and native packages for major Linux distros.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p "$ROOT_DIR/dist"

echo "============================================================"
echo " 1/6  Executável Linux Standalone (PyInstaller ELF)"
echo "============================================================"
"$ROOT_DIR/scripts/build-binary.sh"

echo ""
echo "============================================================"
echo " 2/6  AppImage Portátil (Universal Desktop)"
echo "============================================================"
"$ROOT_DIR/scripts/build-appimage.sh" || echo "AppImage pulado (appimagetool indisponível offline)."

echo ""
echo "============================================================"
echo " 3/6  Tarball Universal Multi-Distro (.tar.gz)"
echo "============================================================"
"$ROOT_DIR/scripts/build-tarball.sh"

echo ""
echo "============================================================"
echo " 4/6  Debian / Ubuntu / Linux Mint / Pop!_OS (.deb)"
echo "============================================================"
"$ROOT_DIR/scripts/build-deb.sh"

echo ""
echo "============================================================"
echo " 5/6  Arch Linux / Manjaro / EndeavourOS (.pkg.tar.*)"
echo "============================================================"
"$ROOT_DIR/scripts/build-arch.sh"

echo ""
echo "============================================================"
echo " 6/6  Fedora / RHEL / Rocky / openSUSE (.rpm)"
echo "============================================================"
if ! "$ROOT_DIR/scripts/build-rpm.sh"; then
    echo "(Dica: instale 'rpm' para habilitar também a geração local do pacote .rpm)"
fi

echo ""
echo "============================================================"
echo " Gerando hashes SHA-256 em dist/SHA256SUMS"
echo "============================================================"
(
    cd "$ROOT_DIR/dist"
    rm -f SHA256SUMS
    sha256sum g7kbd-ui* G7_RGB_Command_Center* 2>/dev/null | tee SHA256SUMS
)

echo ""
echo "Artefatos prontos em: $ROOT_DIR/dist/"
ls -lh "$ROOT_DIR/dist/"
