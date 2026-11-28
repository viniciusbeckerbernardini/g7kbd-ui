# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for standalone frozen runtime support and multi-distro packaging artifacts."""

from __future__ import annotations

import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path

from g7kbd_ui.__main__ import main as app_main
from g7kbd_ui.core.cli_runner import G7KbdRunner
from g7kbd_ui.core.systemd_manager import SystemdManager

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_internal_g7kbd_cli_dispatch(capsys) -> None:
    rc = app_main(["--internal-g7kbd-cli", "--dry-run", "set", "solid:ff6600"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "03 24" in captured.out
    assert "ff 66 00" in captured.out


def test_frozen_resolve_executable_falls_back_to_embedded_cli(monkeypatch, tmp_path: Path) -> None:
    fake_bin = tmp_path / "g7kbd-ui-linux-x86_64"
    fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
    fake_bin.chmod(0o755)

    monkeypatch.setattr("shutil.which", lambda _name: None)
    monkeypatch.setattr("os.path.isfile", lambda p: str(p) == str(fake_bin))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_bin))

    runner = G7KbdRunner()
    argv, display, is_bundled = runner.resolve_executable()
    assert argv == [str(fake_bin), "--internal-g7kbd-cli"]
    assert is_bundled is True
    from g7kbd_ui.i18n import tr
    assert tr("embedded g7kbd") in (display or "")


def test_frozen_resolve_helper_argv_supports_standalone_and_appimage(monkeypatch, tmp_path: Path) -> None:
    fake_bin = tmp_path / "g7kbd-ui-linux-x86_64"
    fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
    fake_appimage = tmp_path / "G7_RGB_Command_Center.AppImage"
    fake_appimage.write_text("#!/bin/sh\n", encoding="utf-8")

    # Hide system-installed pkexec helpers so frozen fallback is exercised
    orig_is_file = Path.is_file
    monkeypatch.setattr(
        Path,
        "is_file",
        lambda self: False if "g7kbd-ui-pkexec-helper" in str(self) else orig_is_file(self),
    )
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_bin))

    monkeypatch.delenv("APPIMAGE", raising=False)
    assert SystemdManager.resolve_helper_argv() == [str(fake_bin), "--internal-pkexec-helper"]

    monkeypatch.setenv("APPIMAGE", str(fake_appimage))
    assert SystemdManager.resolve_helper_argv() == [
        str(fake_appimage),
        "--appimage-extract-and-run",
        "--internal-pkexec-helper",
    ]


def test_polkit_policy_covers_debian_fedora_arch_and_local_paths() -> None:
    policy_path = REPO_ROOT / "data" / "com.github.viniciusbeckerbernardini.g7kbd_ui.policy"
    tree = ET.parse(policy_path)
    exec_paths = {
        elem.text
        for elem in tree.findall(".//annotate[@key='org.freedesktop.policykit.exec.path']")
        if elem.text
    }
    assert "/usr/libexec/g7kbd-ui-pkexec-helper" in exec_paths
    assert "/usr/local/libexec/g7kbd-ui-pkexec-helper" in exec_paths
    assert "/usr/lib/g7kbd-ui/g7kbd-ui-pkexec-helper" in exec_paths


def test_rpm_spec_and_arch_package_structure() -> None:
    spec_text = (REPO_ROOT / "packaging" / "rpm" / "g7kbd-ui.spec").read_text(encoding="utf-8")
    assert "Name:           g7kbd-ui" in spec_text
    assert "python3-pyqt6" in spec_text
    assert "python3-qt6" in spec_text  # openSUSE conditional
    assert "groupadd -r plugdev" in spec_text

    res = subprocess.run(
        [str(REPO_ROOT / "scripts" / "build-arch.sh")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert res.returncode == 0
    pkgs = sorted((REPO_ROOT / "dist").glob("g7kbd-ui-*.pkg.tar.*"))
    assert pkgs, "Expected Arch package in dist/"
    with tarfile.open(pkgs[-1], "r:*") as tf:
        names = set(tf.getnames())
        assert ".PKGINFO" in names
        assert ".INSTALL" in names
        assert "usr/bin/g7kbd-ui" in names
        assert "usr/bin/g7kbd" in names
        assert "usr/lib/g7kbd-ui/g7kbd-ui-pkexec-helper" in names
        assert "usr/lib/udev/rules.d/60-dellg7-keyboard-lights.rules" in names
