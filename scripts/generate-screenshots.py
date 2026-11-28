#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generate crisp offscreen English UI screenshots for documentation and AppStream metadata."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["G7KBD_UI_LANG"] = "en"

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PyQt6.QtGui import QIcon  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from g7kbd_ui.core.controller import AppController  # noqa: E402
from g7kbd_ui.i18n import get_i18n  # noqa: E402
from g7kbd_ui.models.device import (  # noqa: E402
    ConnectionState,
    DeviceInfo,
    DiagnosticReport,
    HidrawDeviceNode,
)
from g7kbd_ui.models.effects import EffectStep, ZoneConfig  # noqa: E402
from g7kbd_ui.ui.main_window import MainWindow  # noqa: E402
from g7kbd_ui.ui.theme import apply_dark_hardware_theme  # noqa: E402


def _flush_and_stabilize(app: QApplication, win: MainWindow) -> None:
    """Stop any page-transition fade animation so the captured frame is at 100% opacity."""
    anim = getattr(win, "_active_fade_anim", None)
    if anim is not None:
        anim.stop()
    for i in range(win.stack.count()):
        w = win.stack.widget(i)
        if w is not None and w.graphicsEffect() is not None:
            w.setGraphicsEffect(None)
    app.processEvents()
    win.visualizer.update()
    app.processEvents()


def main() -> int:
    out_dir = REPO_ROOT / "docs" / "screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication(sys.argv)
    app.setApplicationName("G7 RGB Command Center")
    apply_dark_hardware_theme(app)

    svg_path = REPO_ROOT / "data" / "g7kbd-ui.svg"
    if svg_path.is_file():
        app.setWindowIcon(QIcon(str(svg_path)))

    with tempfile.TemporaryDirectory(prefix="g7kbd-screenshots-") as tmp:
        tmp_path = Path(tmp)
        os.environ["XDG_CONFIG_HOME"] = str(tmp_path)
        get_i18n().save_preference("en")

        conf_file = tmp_path / "g7kbd.conf"
        conf_file.write_text(
            'ARGS="left=morph:00e5ff:ff00a8:1600:220 middle=color:7b2cbf right=morph:ff00a8:00e5ff:1600:220 numpad=pulse:00f5d4:1200:210"\n',
            encoding="utf-8",
        )

        ctrl = AppController(
            dev_mock_mode=False,
            presets_path=tmp_path / "presets.json",
            conf_path=conf_file,
        )

        # Create a custom user preset so the Presets Library shows both Custom & Built-in cards
        cyber_zones = {
            0: ZoneConfig(0, [EffectStep("morph", ["00E5FF", "FF00A8"], 1600, 220)]),
            1: ZoneConfig(1, [EffectStep("color", ["7B2CBF"])]),
            2: ZoneConfig(2, [EffectStep("morph", ["FF00A8", "00E5FF"], 1600, 220)]),
            3: ZoneConfig(3, [EffectStep("pulse", ["00F5D4"], 1200, 210)]),
        }
        ctrl.working_config.zones = {idx: z.clone() for idx, z in cyber_zones.items()}
        ctrl.working_config.brightness_percent = 100
        ctrl.preset_mgr.create_preset(
            name="Neon Synthwave Studio",
            config=ctrl.working_config.clone(),
            description="Dual-morph cyan/magenta main deck with pulsing mint numpad.",
        )

        # Populate realistic connected AW-ELC hardware telemetry
        dev_info = DeviceInfo(
            device_path="/dev/hidraw4",
            firmware="1.0.11",
            platform_id=0x0601,
            zones=4,
            stored_animations=7,
            is_simulated=False,
        )
        ctrl.device_mgr.state = ConnectionState.CONNECTED
        ctrl.device_mgr.device_info = dev_info
        ctrl.device_mgr.last_message = "AW-ELC RGB controller connected on /dev/hidraw4 (firmware 1.0.11)."
        ctrl.last_applied_brightness_percent = 100
        ctrl.last_applied_config = ctrl.working_config.clone()

        report = DiagnosticReport(
            connection_state=ConnectionState.CONNECTED,
            status_message="AW-ELC RGB controller connected on /dev/hidraw4 (firmware 1.0.11).",
            executable_path="/usr/local/bin/g7kbd",
            using_bundled_script=False,
            device_info=dev_info,
            selected_device_override=None,
            detected_hidraw_nodes=[
                HidrawDeviceNode(
                    path="/dev/hidraw4",
                    hid_id="0003:0000187C:00000550",
                    hid_name="Alienware AW-ELC",
                    vendor_id=0x187C,
                    product_id=0x0550,
                    is_aw_elc=True,
                    readable_writable=True,
                )
            ],
            udev_rule_installed=True,
            hwdb_rule_installed=True,
            config_file_exists=True,
            config_file_args='left=morph:00e5ff:ff00a8:1600:220 middle=color:7b2cbf right=morph:ff00a8:00e5ff:1600:220 numpad=pulse:00f5d4:1200:210',
            hotkey_daemon_installed=True,
            hotkey_dim_levels=(0, 50, 100),
            internal_kbd_event_node="/dev/input/event3",
            user_in_plugdev=True,
            pkexec_available=True,
            remediation_hints=[],
        )
        ctrl.build_diagnostic_report = lambda **_kw: report  # type: ignore[method-assign]

        win = MainWindow(ctrl)
        win.resize(1340, 920)
        win.show()
        win._apply_diagnostic_report_to_views(report)
        win.lbl_status_msg.setText("AW-ELC RGB controller connected on /dev/hidraw4 (firmware 1.0.11).")
        win._sync_all_editors()
        win.visualizer._elapsed_ms = 420.0
        _flush_and_stabilize(app, win)

        # 1. Dashboard Overview
        win.navigate_to("dashboard")
        win._apply_diagnostic_report_to_views(report)
        win.lbl_status_msg.setText("AW-ELC RGB controller connected on /dev/hidraw4 (firmware 1.0.11).")
        _flush_and_stabilize(app, win)
        p1 = out_dir / "dashboard.png"
        win.grab().save(str(p1), "PNG")
        print(f"Saved {p1}")

        # 2. Zones & Effects Studio (Morph dual-color 2D HSV pickers + timing sliders)
        ctrl.zone_mgr.select_single_zone(0)
        win.navigate_to("lighting")
        win._sync_all_editors()
        win._apply_diagnostic_report_to_views(report)
        win.lbl_status_msg.setText("Editing Left Zone — Morph (#00E5FF → #FF00A8, 1600 ms, tempo 220).")
        _flush_and_stabilize(app, win)
        p2 = out_dir / "lighting-effects.png"
        win.grab().save(str(p2), "PNG")
        print(f"Saved {p2}")

        # 3. Chained Animations Builder (+ syntax & 7-action hardware capacity meter)
        ctrl.working_config.zones[0] = ZoneConfig(
            0,
            [
                EffectStep("color", ["FF6600"]),
                EffectStep("morph", ["FF6600", "FF0055"], 1400, 220),
                EffectStep("morph", ["FF0055", "00E5FF"], 1400, 220),
                EffectStep("pulse", ["00E5FF"], 900, 240),
            ],
        )
        ctrl.zone_mgr.select_single_zone(0)
        win.navigate_to("chaining")
        win._sync_all_editors()
        win._apply_diagnostic_report_to_views(report)
        win.lbl_status_msg.setText("Chained sequence: 4 steps (6 / 7 hardware actions used on Left Zone).")
        _flush_and_stabilize(app, win)
        p3 = out_dir / "chained-animations.png"
        win.grab().save(str(p3), "PNG")
        print(f"Saved {p3}")

        # Restore synthwave config for remaining views
        ctrl.working_config.zones = {idx: z.clone() for idx, z in cyber_zones.items()}
        ctrl.zone_mgr.select_group("all")
        win._sync_all_editors()

        # 4. Presets Library with 4-zone RGB mini-previews
        win.view_presets.rebuild_preset_cards()
        win.navigate_to("presets")
        win._apply_diagnostic_report_to_views(report)
        win.lbl_status_msg.setText("Preset library ready — 7 presets available (6 built-in, 1 custom).")
        _flush_and_stabilize(app, win)
        p4 = out_dir / "presets-library.png"
        win.grab().save(str(p4), "PNG")
        print(f"Saved {p4}")

        # 5. Persistence & Power-State Flash Slots
        win.view_persistence.combo_slot.setCurrentIndex(5)  # DC Low (0x60)
        win.navigate_to("persistence")
        win._apply_diagnostic_report_to_views(report)
        win.lbl_status_msg.setText("systemd persistence active (/etc/g7kbd.conf) • zero flash wear.")
        _flush_and_stabilize(app, win)
        p5 = out_dir / "persistence-and-slots.png"
        win.grab().save(str(p5), "PNG")
        print(f"Saved {p5}")

        win.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
