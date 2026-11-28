#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build universal Linux portable archive (.tar.gz) bundling the standalone ELF binary + system rules
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

VERSION="$(python3 -c "import tomllib, pathlib; print(tomllib.loads(pathlib.Path('pyproject.toml').read_text())['project']['version'])")"
ARCH="$(uname -m)"
STANDALONE_BIN="$ROOT_DIR/dist/g7kbd-ui-linux-${ARCH}"
BUNDLE_NAME="g7kbd-ui-${VERSION}-linux-${ARCH}"
STAGE_DIR="$ROOT_DIR/build/portable/${BUNDLE_NAME}"
OUT_TAR="$ROOT_DIR/dist/${BUNDLE_NAME}.tar.gz"

if [[ ! -x "$STANDALONE_BIN" ]]; then
    "$ROOT_DIR/scripts/build-binary.sh"
fi

rm -rf "$STAGE_DIR"
mkdir -p \
    "$STAGE_DIR/bin" \
    "$STAGE_DIR/libexec" \
    "$STAGE_DIR/udev" \
    "$STAGE_DIR/etc" \
    "$STAGE_DIR/systemd" \
    "$STAGE_DIR/share/applications" \
    "$STAGE_DIR/share/icons" \
    "$STAGE_DIR/share/polkit" \
    "$STAGE_DIR/share/metainfo"

install -m 755 "$STANDALONE_BIN" "$STAGE_DIR/bin/g7kbd-ui"
install -m 755 "$ROOT_DIR/g7kbd.py" "$STAGE_DIR/bin/g7kbd"
install -m 755 "$ROOT_DIR/g7kbd-hotkeyd.py" "$STAGE_DIR/bin/g7kbd-hotkeyd"
install -m 755 "$ROOT_DIR/g7kbd_ui/helpers/pkexec_helper.py" "$STAGE_DIR/libexec/g7kbd-ui-pkexec-helper"

install -m 644 "$ROOT_DIR/60-dellg7-keyboard-lights.rules" "$STAGE_DIR/udev/"
install -m 644 "$ROOT_DIR/61-g7kbd-hotkey.hwdb" "$STAGE_DIR/udev/"
install -m 644 "$ROOT_DIR/g7kbd.conf" "$STAGE_DIR/etc/g7kbd.conf"
install -m 644 "$ROOT_DIR/systemd/g7kbd.service" \
               "$ROOT_DIR/systemd/g7kbd-resume.service" \
               "$ROOT_DIR/systemd/g7kbd-hotkey.service" \
               "$STAGE_DIR/systemd/"

sed 's|^Exec=g7kbd-ui$|Exec=/usr/local/bin/g7kbd-ui|' "$ROOT_DIR/data/g7kbd-ui.desktop" \
    > "$STAGE_DIR/share/applications/g7kbd-ui.desktop"
chmod 644 "$STAGE_DIR/share/applications/g7kbd-ui.desktop"
install -m 644 "$ROOT_DIR/data/g7kbd-ui.svg" "$STAGE_DIR/share/icons/g7kbd-ui.svg"
install -m 644 "$ROOT_DIR/data/com.github.viniciusbeckerbernardini.g7kbd_ui.policy" "$STAGE_DIR/share/polkit/"
install -m 644 "$ROOT_DIR/data/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml" "$STAGE_DIR/share/metainfo/"

install -m 755 "$ROOT_DIR/packaging/portable/install-portable.sh" "$STAGE_DIR/install.sh"
install -m 755 "$ROOT_DIR/packaging/portable/uninstall-portable.sh" "$STAGE_DIR/uninstall.sh"
install -m 644 "$ROOT_DIR/LICENSE" "$STAGE_DIR/LICENSE"
install -m 644 "$ROOT_DIR/README.md" "$STAGE_DIR/README.md"

ln -sf "bin/g7kbd-ui" "$STAGE_DIR/g7kbd-ui"

tar --owner=0 --group=0 -C "$ROOT_DIR/build/portable" -czf "$OUT_TAR" "$BUNDLE_NAME"
SIZE_HUMAN="$(du -h "$OUT_TAR" | awk '{print $1}')"
echo "Universal tarball successfully created: $OUT_TAR ($SIZE_HUMAN)"
