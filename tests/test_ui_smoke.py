# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offscreen PyQt6 integration tests covering MainWindow, views, dynamic controls, and FlashWarningDialog."""

from __future__ import annotations

from pathlib import Path

from g7kbd_ui.core.controller import AppController
from g7kbd_ui.ui.main_window import MainWindow
from g7kbd_ui.ui.widgets.flash_warning_dialog import FlashWarningDialog


def test_main_window_navigation_and_dynamic_effect_controls(qtbot, tmp_path: Path) -> None:
    ctrl = AppController(
        dev_mock_mode=True,
        presets_path=tmp_path / "presets.json",
        conf_path=tmp_path / "g7kbd.conf",
    )
    win = MainWindow(ctrl)
    qtbot.addWidget(win)
    win.show()

    # Navigate across all 8 views
    for page in (
        "dashboard",
        "lighting",
        "chaining",
        "brightness",
        "presets",
        "persistence",
        "services",
        "diagnostics",
    ):
        win.navigate_to(page)

    # Verify dynamic parameter visibility in LightingView:
    win.navigate_to("lighting")
    lv = win.view_lighting

    # 'color' (solid): 1 color picker visible, secondary hidden, timing hidden
    lv._on_effect_chosen("color")
    assert not lv.picker_primary.isHidden()
    assert lv.picker_secondary.isHidden()
    assert lv.timing_widget.isHidden()

    # 'morph': 2 color pickers visible + timing visible
    lv._on_effect_chosen("morph")
    assert not lv.picker_primary.isHidden()
    assert not lv.picker_secondary.isHidden()
    assert not lv.timing_widget.isHidden()

    # 'rainbow': 0 color pickers visible + timing visible
    lv._on_effect_chosen("rainbow")
    assert lv.picker_primary.isHidden()
    assert lv.picker_secondary.isHidden()
    assert not lv.timing_widget.isHidden()

    # 'off': 0 color pickers, timing hidden, notice visible
    lv._on_effect_chosen("off")
    assert lv.picker_primary.isHidden()
    assert lv.timing_widget.isHidden()
    assert not lv.lbl_no_params.isHidden()

    win.close()


def test_flash_warning_dialog_requires_explicit_acknowledgement(qtbot) -> None:
    dlg = FlashWarningDialog(
        operation_title="Teste --save",
        command_preview="g7kbd set --save all=rainbow",
    )
    qtbot.addWidget(dlg)

    assert dlg.btn_confirm.isEnabled() is False
    dlg.chk_ack.setChecked(True)
    assert dlg.btn_confirm.isEnabled() is True
    dlg.chk_ack.setChecked(False)
    assert dlg.btn_confirm.isEnabled() is False
