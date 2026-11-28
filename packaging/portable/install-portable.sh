#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Universal multi-distro installer for the prebuilt portable bundle of g7kbd-ui.
# Works on ANY Linux distro with udev/systemd (Debian, Ubuntu, Fedora, Arch, openSUSE, Gentoo, Void, Slackware, etc.)
# without requiring python3-pyqt6 to be installed on the system.
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run as root: sudo $0" >&2
    exit 1
fi

cd "$(dirname "$0")"

# Ensure plugdev group exists (Fedora/Arch/openSUSE do not create it by default)
if ! getent group plugdev >/dev/null 2>&1; then
    groupadd -r plugdev 2>/dev/null || true
fi

mkdir -p /usr/local/bin \
         /usr/local/libexec \
         /etc/udev/rules.d \
         /etc/udev/hwdb.d \
         /usr/share/applications \
         /usr/share/icons/hicolor/scalable/apps \
         /usr/share/polkit-1/actions \
         /usr/share/metainfo

install -m 755 bin/g7kbd-ui /usr/local/bin/g7kbd-ui
install -m 755 bin/g7kbd /usr/local/bin/g7kbd
install -m 755 bin/g7kbd-hotkeyd /usr/local/bin/g7kbd-hotkeyd
install -m 755 libexec/g7kbd-ui-pkexec-helper /usr/local/libexec/g7kbd-ui-pkexec-helper

install -m 644 udev/60-dellg7-keyboard-lights.rules /etc/udev/rules.d/
install -m 644 udev/61-g7kbd-hotkey.hwdb /etc/udev/hwdb.d/

if [ ! -f /etc/g7kbd.conf ]; then
    install -m 644 etc/g7kbd.conf /etc/g7kbd.conf
fi

install -m 644 share/applications/g7kbd-ui.desktop /usr/share/applications/g7kbd-ui.desktop
install -m 644 share/icons/g7kbd-ui.svg /usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg
install -m 644 share/polkit/com.github.viniciusbeckerbernardini.g7kbd_ui.policy /usr/share/polkit-1/actions/
install -m 644 share/metainfo/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml /usr/share/metainfo/

if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules || true
    systemd-hwdb update 2>/dev/null || udevadm hwdb --update 2>/dev/null || true
    udevadm trigger || true
fi

if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    mkdir -p /etc/systemd/system
    install -m 644 systemd/g7kbd.service systemd/g7kbd-resume.service systemd/g7kbd-hotkey.service /etc/systemd/system/
    systemctl daemon-reload || true
    systemctl enable g7kbd.service g7kbd-resume.service g7kbd-hotkey.service || true
    systemctl start g7kbd.service g7kbd-hotkey.service || true
fi

echo "G7 RGB Command Center (universal binary) successfully installed to /usr/local/bin/g7kbd-ui"
