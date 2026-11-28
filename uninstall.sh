#!/bin/sh
# Remove everything install.sh installed (keeps /etc/g7kbd.conf).
# Run as root: sudo ./uninstall.sh
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run as root: sudo $0" >&2
    exit 1
fi

systemctl disable --now g7kbd.service g7kbd-resume.service g7kbd-hotkey.service 2>/dev/null || true
rm -f /etc/systemd/system/g7kbd.service /etc/systemd/system/g7kbd-resume.service \
      /etc/systemd/system/g7kbd-hotkey.service
rm -f /etc/udev/rules.d/60-dellg7-keyboard-lights.rules
rm -f /etc/udev/hwdb.d/61-g7kbd-hotkey.hwdb
rm -f /usr/local/bin/g7kbd /usr/local/bin/g7kbd-hotkeyd /usr/local/bin/g7kbd-ui
rm -f /usr/local/libexec/g7kbd-ui-pkexec-helper
rm -rf /usr/local/share/g7kbd-ui
rm -f /usr/share/applications/g7kbd-ui.desktop
rm -f /usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg
rm -f /usr/share/polkit-1/actions/com.github.viniciusbeckerbernardini.g7kbd_ui.policy
rm -f /usr/share/metainfo/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml

systemctl daemon-reload
udevadm control --reload-rules
systemd-hwdb update

echo "Uninstalled g7kbd and g7kbd-ui. /etc/g7kbd.conf was kept; remove it manually if unwanted."
