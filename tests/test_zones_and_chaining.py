# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for ZoneManager, EffectManager, and action chaining limits."""

from __future__ import annotations

import pytest

import g7kbd
from g7kbd_ui.core.command_builder import CommandBuilder
from g7kbd_ui.core.effects_manager import EffectManager
from g7kbd_ui.core.zones import ZoneManager
from g7kbd_ui.models.constants import DEFAULT_PERIOD_MS, DEFAULT_TEMPO
from g7kbd_ui.models.effects import EffectStep, KeyboardLightingConfig, ZoneConfig


def test_zone_selection_modes_and_isolated_updates() -> None:
    zm = ZoneManager(zone_count=4)
    cfg = KeyboardLightingConfig(
        zones={i: ZoneConfig(i, [EffectStep("color", ["FFFFFF"])]) for i in range(4)}
    )

    assert zm.selected_zones == {0, 1, 2, 3}
    assert zm.selection_mode == "all"

    zm.select_single_zone(3)
    assert zm.selected_zones == {3}
    assert zm.selection_mode == "numpad"

    # Updating selected zone (numpad) must leave zones 0, 1, 2 untouched!
    zm.apply_steps_to_selected(cfg, [EffectStep("pulse", ["FF0000"], 800, 200)])
    assert cfg.zones[0].steps[0].colors == ["FFFFFF"]
    assert cfg.zones[1].steps[0].colors == ["FFFFFF"]
    assert cfg.zones[2].steps[0].colors == ["FFFFFF"]
    assert cfg.zones[3].steps[0].effect == "pulse"
    assert cfg.zones[3].steps[0].colors == ["FF0000"]

    zm.select_group("kb")
    assert zm.selected_zones == {0, 1, 2}
    assert zm.selection_mode == "kb"

    # Toggle individual zones
    zm.select_single_zone(0)
    zm.toggle_zone(2)
    assert zm.selected_zones == {0, 2}
    assert zm.selection_mode == "custom"


def test_action_chaining_syntax_and_hardware_7_action_limit() -> None:
    # 1 (color) + 2 (morph) + 2 (morph) = 5 actions <= 7 (valid!)
    zcfg = ZoneConfig(
        zone_index=0,
        steps=[
            EffectStep("color", ["FF0000"]),
            EffectStep("morph", ["FF0000", "0000FF"], 1500, 220),
            EffectStep("morph", ["0000FF", "FF0000"], 1500, 220),
        ],
    )
    assert zcfg.total_hardware_actions == 5
    zcfg.validate()

    cfg = KeyboardLightingConfig(zones={0: zcfg})
    argv = CommandBuilder.build_set_args(cfg, active_zones={0})
    assert argv == ["set", "left=color:ff0000+morph:ff0000:0000ff:1500:220+morph:0000ff:ff0000:1500:220"]

    # Verify upstream g7kbd expands to exact 5 low-level actions
    expanded = g7kbd.specs_to_zone_actions(argv[1:], [0, 1, 2, 3], DEFAULT_PERIOD_MS, DEFAULT_TEMPO)
    assert len(expanded[0]) == 5

    # 4 morph steps = 8 hardware actions (> 7 max!) -> must raise ValueError!
    too_many = ZoneConfig(
        zone_index=0,
        steps=[EffectStep("morph", ["FF0000", "00FF00"]) for _ in range(4)],
    )
    assert too_many.total_hardware_actions == 8
    with pytest.raises(ValueError, match="maximum supported: 7"):
        too_many.validate()

    # Spectrum (7 actions) + Solid (1 action) = 8 actions -> must raise ValueError!
    spectrum_plus_one = ZoneConfig(
        zone_index=1,
        steps=[EffectStep("spectrum", []), EffectStep("color", ["FFFFFF"])],
    )
    with pytest.raises(ValueError, match="8 actions configured"):
        spectrum_plus_one.validate()


def test_effect_preview_sampler_handles_all_effects_and_brightness() -> None:
    for eff in ("color", "pulse", "morph", "breathe", "spectrum", "rainbow", "off"):
        z = ZoneConfig(0, [EffectStep(eff, [])])
        r, g, b = EffectManager.sample_zone_rgb(z, elapsed_ms=350.0, brightness_percent=100)
        assert 0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255

    # Rainbow phase-shifts across zones
    z0 = ZoneConfig(0, [EffectStep("rainbow", [])])
    z2 = ZoneConfig(2, [EffectStep("rainbow", [])])
    assert EffectManager.sample_zone_rgb(z0, 100.0, 100) != EffectManager.sample_zone_rgb(z2, 100.0, 100)

    # Zero brightness always yields (0, 0, 0)
    z_bright = ZoneConfig(0, [EffectStep("color", ["FFFFFF"])])
    assert EffectManager.sample_zone_rgb(z_bright, 0.0, brightness_percent=0) == (0, 0, 0)
