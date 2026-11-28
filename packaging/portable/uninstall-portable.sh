#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Uninstall portable g7kbd-ui installation (/usr/local). Keeps /etc/g7kbd.conf unless --purge is passed.
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run as root: sudo $0" >&2
    exit 1
fi

if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    systemctl disable --now g7kbd.service g7kbd-resume.service g7kbd-hotkey.service 2>/dev/null || true
fi

rm -f /etc/systemd/system/g7kbd.service \
      /etc/systemd/system/g7kbd-resume.service \
      /etc/systemd/system/g7kbd-hotkey.service \
      /etc/udev/rules.d/60-dellg7-keyboard-lights.rules \
      /etc/udev/hwdb.d/61-g7kbd-hotkey.hwdb \
      /usr/local/bin/g7kbd \
      /usr/local/bin/g7kbd-hotkeyd \
      /usr/local/bin/g7kbd-ui \
      /usr/local/libexec/g7kbd-ui-pkexec-helper \
      /usr/share/applications/g7kbd-ui.desktop \
      /usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg \
      /usr/share/polkit-1/actions/com.github.viniciusbeckerbernardini.g7kbd_ui.policy \
      /usr/share/metainfo/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml

if [ "${1:-}" = "--purge" ]; then
    rm -f /etc/g7kbd.conf
fi

if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules || true
    systemd-hwdb update 2>/dev/null || udevadm hwdb --update 2>/dev/null || true
    udevadm trigger || true
fi

if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    systemctl daemon-reload || true
fi

echo "G7 RGB Command Center uninstalled."
