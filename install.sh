#!/bin/sh
# Install g7kbd + g7kbd-ui system-wide: CLI, GUI, PolicyKit helper, udev/hwdb rules, and systemd services.
# Run as root: sudo ./install.sh [--cli-only]
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run as root: sudo $0" >&2
    exit 1
fi

CLI_ONLY=0
if [ "${1:-}" = "--cli-only" ]; then
    CLI_ONLY=1
fi

cd "$(dirname "$0")"

BIN=/usr/local/bin/g7kbd
SHARE_UI=/usr/local/share/g7kbd-ui
HELPER=/usr/local/libexec/g7kbd-ui-pkexec-helper

install -m 755 g7kbd.py "$BIN"
install -m 755 g7kbd-hotkeyd.py "$BIN-hotkeyd"
install -m 644 60-dellg7-keyboard-lights.rules /etc/udev/rules.d/
install -m 644 61-g7kbd-hotkey.hwdb /etc/udev/hwdb.d/
install -m 644 systemd/g7kbd.service systemd/g7kbd-resume.service \
               systemd/g7kbd-hotkey.service /etc/systemd/system/

# Keep an existing config; install the default only on first install
if [ ! -f /etc/g7kbd.conf ]; then
    install -m 644 g7kbd.conf /etc/g7kbd.conf
fi

if [ "$CLI_ONLY" -eq 0 ]; then
    mkdir -p "$SHARE_UI" /usr/local/libexec \
             /usr/share/applications \
             /usr/share/icons/hicolor/scalable/apps \
             /usr/share/polkit-1/actions \
             /usr/share/metainfo

    rm -rf "$SHARE_UI/g7kbd_ui"
    cp -r g7kbd_ui "$SHARE_UI/g7kbd_ui"
    find "$SHARE_UI/g7kbd_ui" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
    install -m 755 g7kbd.py "$SHARE_UI/g7kbd.py"
    install -m 755 g7kbd-ui /usr/local/bin/g7kbd-ui
    install -m 755 g7kbd_ui/helpers/pkexec_helper.py "$HELPER"
    install -m 644 data/g7kbd-ui.desktop /usr/share/applications/g7kbd-ui.desktop
    install -m 644 data/g7kbd-ui.svg /usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg
    install -m 644 data/com.github.viniciusbeckerbernardini.g7kbd_ui.policy /usr/share/polkit-1/actions/
    install -m 644 data/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml /usr/share/metainfo/
fi

if ! getent group plugdev >/dev/null 2>&1; then
    groupadd -r plugdev 2>/dev/null || true
fi

udevadm control --reload-rules
systemd-hwdb update 2>/dev/null || udevadm hwdb --update 2>/dev/null || true
udevadm trigger
systemctl daemon-reload
systemctl enable g7kbd.service g7kbd-resume.service g7kbd-hotkey.service
systemctl start g7kbd.service g7kbd-hotkey.service || true

echo
echo "Installed g7kbd CLI and g7kbd-ui graphical interface."
echo "- Launch GUI from KDE/desktop menu ('G7 RGB Command Center') or run: g7kbd-ui"
echo "- Ad-hoc CLI control (no root needed): g7kbd solid:ff6600"
