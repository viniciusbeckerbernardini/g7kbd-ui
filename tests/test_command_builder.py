# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for CommandBuilder, SpecParser, and exact compatibility with upstream g7kbd.py."""

from __future__ import annotations

import pytest

import g7kbd
from g7kbd_ui.core.command_builder import CommandBuilder, DangerousCommandError, SpecParser
from g7kbd_ui.models.constants import DEFAULT_PERIOD_MS, DEFAULT_TEMPO
from g7kbd_ui.models.effects import (
    EffectStep,
    KeyboardLightingConfig,
    TimingDefaults,
    ZoneConfig,
    brightness_to_dim,
    dim_to_brightness,
)


def test_solid_all_zones_collapses_to_all() -> None:
    cfg = KeyboardLightingConfig(
        zones={i: ZoneConfig(i, [EffectStep("color", ["FF6600"])]) for i in range(4)}
    )
    argv = CommandBuilder.build_set_args(cfg)
    assert argv == ["set", "all=color:ff6600"]


def test_kb_and_numpad_collapse_cleanly() -> None:
    cfg = KeyboardLightingConfig(
        zones={
            0: ZoneConfig(0, [EffectStep("color", ["FFFFFF"])]),
            1: ZoneConfig(1, [EffectStep("color", ["FFFFFF"])]),
            2: ZoneConfig(2, [EffectStep("color", ["FFFFFF"])]),
            3: ZoneConfig(3, [EffectStep("pulse", ["FF0000"], 1200, 200)]),
        }
    )
    argv = CommandBuilder.build_set_args(cfg)
    assert argv == ["set", "kb=color:ffffff", "numpad=pulse:ff0000:1200:200"]

    # Prove 100% compatibility with upstream g7kbd.specs_to_zone_actions!
    specs = argv[1:]
    upstream_actions = g7kbd.specs_to_zone_actions(specs, [0, 1, 2, 3], DEFAULT_PERIOD_MS, DEFAULT_TEMPO)
    assert upstream_actions[0] == [(g7kbd.MODE_COLOR, 2000, 0xFA, 0xFFFFFF)]
    assert upstream_actions[1] == [(g7kbd.MODE_COLOR, 2000, 0xFA, 0xFFFFFF)]
    assert upstream_actions[2] == [(g7kbd.MODE_COLOR, 2000, 0xFA, 0xFFFFFF)]
    assert upstream_actions[3] == [(g7kbd.MODE_PULSE, 1200, 200, 0xFF0000)]


def test_four_distinct_zones_emit_individual_specs_matching_upstream() -> None:
    cfg = KeyboardLightingConfig(
        zones={
            0: ZoneConfig(0, [EffectStep("morph", ["FF0000", "0000FF"], 1500, 210)]),
            1: ZoneConfig(1, [EffectStep("breathe", ["800080"], 1800, 250)]),
            2: ZoneConfig(2, [EffectStep("spectrum", [], 2000, 250)]),
            3: ZoneConfig(3, [EffectStep("off", [])]),
        }
    )
    argv = CommandBuilder.build_set_args(cfg)
    assert argv == [
        "set",
        "left=morph:ff0000:0000ff:1500:210",
        "middle=breathe:800080:1800",
        "right=spectrum",
        "numpad=off",
    ]
    upstream = g7kbd.specs_to_zone_actions(argv[1:], [0, 1, 2, 3], DEFAULT_PERIOD_MS, DEFAULT_TEMPO)
    assert len(upstream[0]) == 2  # morph = 2 actions
    assert len(upstream[1]) == 2  # breathe = 2 actions
    assert len(upstream[2]) == 7  # spectrum = 7 actions
    assert upstream[3] == [(g7kbd.MODE_COLOR, 2000, 0xFA, 0x000000)]


def test_global_flags_save_and_power_slots() -> None:
    cfg = KeyboardLightingConfig(
        zones={i: ZoneConfig(i, [EffectStep("rainbow", [], 1000, 180)]) for i in range(4)},
        defaults=TimingDefaults(period_ms=1000, tempo=180),
    )
    save_argv = CommandBuilder.build_set_args(
        cfg,
        save=True,
        device_override="/dev/hidraw4",
        verbose=True,
        dry_run=True,
    )
    assert save_argv == [
        "-d",
        "/dev/hidraw4",
        "-v",
        "--dry-run",
        "set",
        "--period",
        "1000",
        "--tempo",
        "180",
        "--save",
        "all=rainbow",
    ]

    slot_argv = CommandBuilder.build_set_args(cfg, slot=0x60)
    assert "--slot" in slot_argv and "0x60" in slot_argv

    with pytest.raises(ValueError, match="--save e --slot"):
        CommandBuilder.build_set_args(cfg, save=True, slot=0x60)

    with pytest.raises(ValueError, match="Slot de energia inválido"):
        CommandBuilder.build_set_args(cfg, slot=0x99)


def test_brightness_and_dim_semantic_inversion() -> None:
    assert brightness_to_dim(100) == 0
    assert brightness_to_dim(50) == 50
    assert brightness_to_dim(0) == 100
    assert dim_to_brightness(0) == 100
    assert dim_to_brightness(100) == 0

    assert CommandBuilder.build_dim_args(brightness_percent=100) == ["dim", "0"]
    assert CommandBuilder.build_dim_args(brightness_percent=0) == ["dim", "100"]
    assert CommandBuilder.build_dim_args(brightness_percent=65, zones={0, 1, 2}) == [
        "dim",
        "35",
        "-z",
        "kb",
    ]
    assert CommandBuilder.build_dim_args(brightness_percent=40, zones={0, 3}) == [
        "dim",
        "60",
        "-z",
        "left,numpad",
    ]


def test_raw_packet_validation_and_erase_flash_protection() -> None:
    assert CommandBuilder.build_raw_args("03 20 02") == ["raw", "03", "20", "02"]
    assert CommandBuilder.build_raw_args("0x03, 0x20, 0x00") == ["raw", "03", "20", "00"]
    assert CommandBuilder.build_raw_args("032001") == ["raw", "03", "20", "01"]

    with pytest.raises(ValueError, match="primeiro byte"):
        CommandBuilder.build_raw_args("01 20 00")

    with pytest.raises(DangerousCommandError, match="0xFF"):
        CommandBuilder.build_raw_args("03 FF 00")

    with pytest.raises(ValueError, match="33 bytes"):
        CommandBuilder.build_raw_args(" ".join(["03"] * 34))


def test_spec_parser_roundtrip_and_positional_colors() -> None:
    cfg1 = SpecParser.parse_args_string("red green blue white")
    assert cfg1.zones[0].steps[0].colors == ["FF0000"]
    assert cfg1.zones[1].steps[0].colors == ["00FF00"]
    assert cfg1.zones[2].steps[0].colors == ["0000FF"]
    assert cfg1.zones[3].steps[0].colors == ["FFFFFF"]

    cfg2 = SpecParser.parse_args_string("kb=white numpad=pulse:red:900:210")
    assert cfg2.zones[0].steps[0].colors == ["FFFFFF"]
    assert cfg2.zones[2].steps[0].colors == ["FFFFFF"]
    assert cfg2.zones[3].steps[0].effect == "pulse"
    assert cfg2.zones[3].steps[0].period_ms == 900
    assert cfg2.zones[3].steps[0].tempo == 210

    re_emitted = CommandBuilder.format_systemd_conf_args(cfg2)
    assert re_emitted == "kb=color:ffffff numpad=pulse:ff0000:900:210"
