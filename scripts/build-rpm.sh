#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build native .rpm package for Fedora / RHEL / Rocky / AlmaLinux / openSUSE
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v rpmbuild >/dev/null 2>&1; then
    echo "Aviso: 'rpmbuild' não encontrado neste sistema." >&2
    echo "Para gerar pacotes .rpm localmente:" >&2
    echo "  - Debian/Ubuntu: sudo apt install rpm" >&2
    echo "  - Fedora/RHEL:   sudo dnf install rpm-build" >&2
    echo "  - openSUSE:      sudo zypper install rpm-build" >&2
    exit 2
fi

VERSION="$(python3 -c "import tomllib, pathlib; print(tomllib.loads(pathlib.Path('pyproject.toml').read_text())['project']['version'])")"
RPM_TOPDIR="$ROOT_DIR/build/rpmbuild"
OUT_DIR="$ROOT_DIR/dist"
SRC_PREFIX="g7kbd-ui-${VERSION}"

rm -rf "$RPM_TOPDIR"
mkdir -p "$RPM_TOPDIR"/{BUILD,RPMS,SOURCES,SPECS,SRPMS} "$OUT_DIR"

# Create clean source archive for rpmbuild
STAGE_SRC="$RPM_TOPDIR/SOURCES/$SRC_PREFIX"
mkdir -p "$STAGE_SRC"
cp -a \
    LICENSE README.md pyproject.toml g7kbd.conf \
    60-dellg7-keyboard-lights.rules 61-g7kbd-hotkey.hwdb \
    g7kbd.py g7kbd-hotkeyd.py g7kbd-ui \
    g7kbd_ui data docs systemd \
    "$STAGE_SRC/"
find "$STAGE_SRC" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

tar -C "$RPM_TOPDIR/SOURCES" -czf "$RPM_TOPDIR/SOURCES/${SRC_PREFIX}.tar.gz" "$SRC_PREFIX"
rm -rf "$STAGE_SRC"

cp "$ROOT_DIR/packaging/rpm/g7kbd-ui.spec" "$RPM_TOPDIR/SPECS/g7kbd-ui.spec"

rpmbuild \
    --define "_topdir $RPM_TOPDIR" \
    --define "_udevrulesdir /usr/lib/udev/rules.d" \
    --define "_udevhwdbdir /usr/lib/udev/hwdb.d" \
    --define "_unitdir /usr/lib/systemd/system" \
    -bb "$RPM_TOPDIR/SPECS/g7kbd-ui.spec"

find "$RPM_TOPDIR/RPMS" -name "*.rpm" -exec cp -f {} "$OUT_DIR/" \;
echo "Pacote(s) .rpm copiado(s) para $OUT_DIR:"
ls -lh "$OUT_DIR"/*.rpm
