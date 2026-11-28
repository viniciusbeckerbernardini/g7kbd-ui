# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for PolicyKit privileged helper validation and SystemdManager/PersistenceManager."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from g7kbd_ui.core.persistence_manager import PersistenceManager
from g7kbd_ui.core.systemd_manager import SystemdManager
from g7kbd_ui.helpers import pkexec_helper
from g7kbd_ui.models.device import CliErrorKind


def test_pkexec_helper_writes_valid_conf_and_rejects_unsafe_inputs(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("G7KBD_UI_TEST_ALLOW_CUSTOM_PATHS", "1")
    conf = tmp_path / "g7kbd.conf"

    rc = pkexec_helper.main(["write-conf", "--path", str(conf), "--args", "kb=color:ffffff numpad=pulse:ff0000"])
    assert rc == 0
    written = conf.read_text(encoding="utf-8")
    assert 'ARGS="kb=color:ffffff numpad=pulse:ff0000"' in written

    # Reject shell injection characters
    rc_inj = pkexec_helper.main(["write-conf", "--path", str(conf), "--args", "red; rm -rf /"])
    assert rc_inj == 2

    # Reject --save in /etc/g7kbd.conf so boot service never wears out controller flash!
    rc_save = pkexec_helper.main(["write-conf", "--path", str(conf), "--args", "--save rainbow"])
    assert rc_save == 2


def test_pkexec_helper_updates_hotkey_dim_levels(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("G7KBD_UI_TEST_ALLOW_CUSTOM_PATHS", "1")
    daemon = tmp_path / "g7kbd-hotkeyd"
    daemon.write_text(
        "#!/usr/bin/env python3\nDIM_LEVELS = (0, 50, 100)\nprint(DIM_LEVELS)\n",
        encoding="utf-8",
    )
    daemon.chmod(0o755)

    rc = pkexec_helper.main(
        ["set-hotkey-levels", "--daemon-path", str(daemon), "--levels", "0,25,60,100"]
    )
    assert rc == 0
    assert "DIM_LEVELS = (0, 25, 60, 100)" in daemon.read_text(encoding="utf-8")

    # Reject out-of-range dim value
    rc_bad = pkexec_helper.main(
        ["set-hotkey-levels", "--daemon-path", str(daemon), "--levels", "0,150"]
    )
    assert rc_bad == 2


def test_pkexec_cancellation_and_missing_pkexec_handling(tmp_path: Path) -> None:
    sys_mgr = SystemdManager()
    with patch.object(sys_mgr, "pkexec_path", return_value=None):
        res = sys_mgr.control_service("g7kbd.service", "restart")
    assert res.ok is False
    assert res.error_kind == CliErrorKind.PRIVILEGE_FAILED

    # Read /etc/g7kbd.conf without privileges via PersistenceManager
    conf = tmp_path / "g7kbd.conf"
    conf.write_text('# comment\nARGS="all=breathe:800080:1500"\n', encoding="utf-8")
    from g7kbd_ui.core.cli_runner import G7KbdRunner

    pm = PersistenceManager(G7KbdRunner(), sys_mgr, conf_path=conf)
    assert pm.read_systemd_args() == "all=breathe:800080:1500"
    cfg = pm.load_systemd_config_model()
    assert cfg is not None
    assert cfg.zones[0].steps[0].effect == "breathe"
    assert cfg.zones[0].steps[0].colors == ["800080"]
