Name:           g7kbd-ui
Version:        1.0.0
Release:        1%{?dist}
Summary:        Graphical RGB keyboard command center for Dell G-Series laptops
License:        AGPL-3.0-or-later
URL:            https://github.com/viniciusbeckerbernardini/g7kbd-ui
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch

BuildRequires:  python3
%if 0%{?suse_version}
Requires:       python3
Requires:       python3-qt6
Requires:       polkit
Requires:       udev
%else
Requires:       python3
Requires:       python3-pyqt6
Requires:       polkit
Requires:       systemd-udev
%endif

%description
Native Qt 6 graphical interface and CLI tools (g7kbd) for controlling the
4-zone Alienware AW-ELC USB HID RGB keyboard controller (187c:0550 / 187c:0551)
found on Dell G-Series laptops (G7 7590, G5 5590, G5 5500, G7 7790, G7 7700).

Includes live zone preview, solid/pulse/morph/breathe/spectrum/rainbow effects,
multi-action zone chaining, brightness control, presets, controller flash
persistence, PolicyKit integration, udev/hwdb rules, and systemd services.

%prep
%autosetup -n %{name}-%{version}

%build
# Pure Python + Qt 6 application; no compilation step required.

%install
install -d %{buildroot}%{_bindir}
install -d %{buildroot}%{_libexecdir}
install -d %{buildroot}%{_datadir}/g7kbd-ui
install -d %{buildroot}%{_datadir}/applications
install -d %{buildroot}%{_datadir}/icons/hicolor/scalable/apps
install -d %{buildroot}%{_datadir}/polkit-1/actions
install -d %{buildroot}%{_datadir}/metainfo
install -d %{buildroot}%{_udevrulesdir}
install -d %{buildroot}%{_udevhwdbdir}
install -d %{buildroot}%{_unitdir}
install -d %{buildroot}%{_sysconfdir}

# Python UI package + bundled CLI fallback
cp -a g7kbd_ui %{buildroot}%{_datadir}/g7kbd-ui/g7kbd_ui
find %{buildroot}%{_datadir}/g7kbd-ui -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || :
install -m 0755 g7kbd.py %{buildroot}%{_datadir}/g7kbd-ui/g7kbd.py

# Executables
install -m 0755 g7kbd-ui %{buildroot}%{_bindir}/g7kbd-ui
install -m 0755 g7kbd.py %{buildroot}%{_bindir}/g7kbd
install -m 0755 g7kbd-hotkeyd.py %{buildroot}%{_bindir}/g7kbd-hotkeyd
install -m 0755 g7kbd_ui/helpers/pkexec_helper.py %{buildroot}%{_libexecdir}/g7kbd-ui-pkexec-helper

# System configuration & udev/hwdb
install -m 0644 g7kbd.conf %{buildroot}%{_sysconfdir}/g7kbd.conf
install -m 0644 60-dellg7-keyboard-lights.rules %{buildroot}%{_udevrulesdir}/60-dellg7-keyboard-lights.rules
install -m 0644 61-g7kbd-hotkey.hwdb %{buildroot}%{_udevhwdbdir}/61-g7kbd-hotkey.hwdb

# systemd units rewritten for /usr/bin paths
for unit in g7kbd.service g7kbd-resume.service g7kbd-hotkey.service; do
    sed 's|/usr/local/bin/|/usr/bin/|g' "systemd/${unit}" > "%{buildroot}%{_unitdir}/${unit}"
    chmod 0644 "%{buildroot}%{_unitdir}/${unit}"
done

# Desktop, SVG icon, PolicyKit, AppStream
install -m 0644 data/g7kbd-ui.desktop %{buildroot}%{_datadir}/applications/g7kbd-ui.desktop
install -m 0644 data/g7kbd-ui.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/g7kbd-ui.svg
install -m 0644 data/com.github.viniciusbeckerbernardini.g7kbd_ui.policy %{buildroot}%{_datadir}/polkit-1/actions/com.github.viniciusbeckerbernardini.g7kbd_ui.policy
install -m 0644 data/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml %{buildroot}%{_datadir}/metainfo/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml

%pre
getent group plugdev >/dev/null 2>&1 || groupadd -r plugdev >/dev/null 2>&1 || :

%post
if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules >/dev/null 2>&1 || :
    systemd-hwdb update >/dev/null 2>&1 || udevadm hwdb --update >/dev/null 2>&1 || :
    udevadm trigger >/dev/null 2>&1 || :
fi
if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    systemctl daemon-reload >/dev/null 2>&1 || :
    if [ "$1" -eq 1 ]; then
        systemctl enable g7kbd.service g7kbd-resume.service g7kbd-hotkey.service >/dev/null 2>&1 || :
    fi
fi

%preun
if [ "$1" -eq 0 ] && command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    systemctl disable --now g7kbd.service g7kbd-resume.service g7kbd-hotkey.service >/dev/null 2>&1 || :
fi

%postun
if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules >/dev/null 2>&1 || :
fi
if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    systemctl daemon-reload >/dev/null 2>&1 || :
fi

%files
%license LICENSE
%doc README.md docs/advanced.md docs/protocol.md docs/ui-architecture.md
%config(noreplace) %{_sysconfdir}/g7kbd.conf
%{_bindir}/g7kbd-ui
%{_bindir}/g7kbd
%{_bindir}/g7kbd-hotkeyd
%{_libexecdir}/g7kbd-ui-pkexec-helper
%{_datadir}/g7kbd-ui
%{_datadir}/applications/g7kbd-ui.desktop
%{_datadir}/icons/hicolor/scalable/apps/g7kbd-ui.svg
%{_datadir}/polkit-1/actions/com.github.viniciusbeckerbernardini.g7kbd_ui.policy
%{_datadir}/metainfo/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml
%{_udevrulesdir}/60-dellg7-keyboard-lights.rules
%{_udevhwdbdir}/61-g7kbd-hotkey.hwdb
%{_unitdir}/g7kbd.service
%{_unitdir}/g7kbd-resume.service
%{_unitdir}/g7kbd-hotkey.service

%changelog
* Sat Nov 28 2026 Vinícius Becker Bernardini <26171275+viniciusbeckerbernardini@users.noreply.github.com> - 1.0.0-1
- Initial RPM release for Fedora, RHEL, Rocky, AlmaLinux, and openSUSE
