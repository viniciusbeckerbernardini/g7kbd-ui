#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build native .rpm package for Fedora / RHEL / Rocky / AlmaLinux / openSUSE
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v rpmbuild >/dev/null 2>&1; then
    echo "Warning: 'rpmbuild' not found on this system." >&2
    echo "To build .rpm packages locally:" >&2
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

# On non-RPM hosts (Debian/Ubuntu) the RPM database is empty, so BuildRequires
# can never be satisfied even when python3 is installed: skip the check there.
RPMBUILD_EXTRA=()
if ! rpm -q python3 >/dev/null 2>&1; then
    echo "Note: python3 not registered in the RPM database (non-RPM host); building with --nodeps."
    RPMBUILD_EXTRA+=(--nodeps)
fi

rpmbuild \
    "${RPMBUILD_EXTRA[@]}" \
    --define "_topdir $RPM_TOPDIR" \
    --define "_udevrulesdir /usr/lib/udev/rules.d" \
    --define "_udevhwdbdir /usr/lib/udev/hwdb.d" \
    --define "_unitdir /usr/lib/systemd/system" \
    -bb "$RPM_TOPDIR/SPECS/g7kbd-ui.spec"

find "$RPM_TOPDIR/RPMS" -name "*.rpm" -exec cp -f {} "$OUT_DIR/" \;
echo ".rpm package(s) copied to $OUT_DIR:"
ls -lh "$OUT_DIR"/*.rpm
