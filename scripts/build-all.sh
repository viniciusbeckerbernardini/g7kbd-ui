#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build standalone executable, AppImage, universal tarball, and native packages for major Linux distros.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p "$ROOT_DIR/dist"

echo "============================================================"
echo " 1/6  Standalone Linux Executable (PyInstaller ELF)"
echo "============================================================"
"$ROOT_DIR/scripts/build-binary.sh"

echo ""
echo "============================================================"
echo " 2/6  Portable AppImage (Universal Desktop)"
echo "============================================================"
"$ROOT_DIR/scripts/build-appimage.sh" || echo "AppImage skipped (appimagetool unavailable offline)."

echo ""
echo "============================================================"
echo " 3/6  Universal Multi-Distro Tarball (.tar.gz)"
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
    echo "(Tip: install 'rpm' / 'rpm-build' to also build .rpm packages locally)"
fi

echo ""
echo "============================================================"
echo " Generating SHA-256 checksums in dist/SHA256SUMS"
echo "============================================================"
(
    cd "$ROOT_DIR/dist"
    rm -f SHA256SUMS
    sha256sum g7kbd-ui* G7_RGB_Command_Center* 2>/dev/null | tee SHA256SUMS
)

echo ""
echo "Artifacts ready in: $ROOT_DIR/dist/"
ls -lh "$ROOT_DIR/dist/"
