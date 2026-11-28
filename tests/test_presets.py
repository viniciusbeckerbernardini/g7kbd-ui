# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for PresetManager CRUD, JSON persistence, import/export, and color history."""

from __future__ import annotations

from pathlib import Path

import pytest

from g7kbd_ui.core.presets_manager import PresetManager
from g7kbd_ui.models.effects import EffectStep, KeyboardLightingConfig, ZoneConfig


def test_preset_crud_and_json_persistence(tmp_path: Path) -> None:
    storage = tmp_path / "presets.json"
    mgr = PresetManager(storage_path=storage)

    builtins = mgr.builtin_presets()
    assert len(builtins) >= 5

    custom_cfg = KeyboardLightingConfig(
        zones={
            0: ZoneConfig(0, [EffectStep("morph", ["FF0000", "FF6600"], 1100, 210)]),
            1: ZoneConfig(1, [EffectStep("color", ["FFFFFF"])]),
            2: ZoneConfig(2, [EffectStep("color", ["FFFFFF"])]),
            3: ZoneConfig(3, [EffectStep("pulse", ["00FFFF"], 900, 240)]),
        },
        brightness_percent=80,
    )
    created = mgr.create_preset("Setup Jogo", custom_cfg, description="Zonas mistas")
    assert storage.is_file()

    # Reload from disk into a fresh manager instance
    mgr2 = PresetManager(storage_path=storage)
    loaded = mgr2.get_preset(created.id)
    assert loaded is not None
    assert loaded.name == "Setup Jogo"
    assert loaded.config.brightness_percent == 80
    assert loaded.config.zones[0].steps[0].effect == "morph"
    assert loaded.config.zones[3].steps[0].colors == ["00FFFF"]

    # Update user preset
    mgr2.update_preset(created.id, name="Setup Jogo V2")
    assert mgr2.get_preset(created.id).name == "Setup Jogo V2"

    # Built-in presets cannot be overwritten/deleted directly
    with pytest.raises(ValueError):
        mgr2.update_preset(builtins[0].id, name="Hack")
    assert mgr2.delete_preset(builtins[0].id) is False

    # Export and Import preset
    export_file = tmp_path / "exported.json"
    mgr2.export_preset_file(created.id, export_file)
    imported = mgr2.import_preset_file(export_file)
    assert imported.id != created.id
    assert imported.name == "Setup Jogo V2"

    # Delete user preset
    assert mgr2.delete_preset(created.id) is True
    assert mgr2.get_preset(created.id) is None


def test_recent_color_history(tmp_path: Path) -> None:
    storage = tmp_path / "presets.json"
    mgr = PresetManager(storage_path=storage)
    mgr.record_color("#12ab34")
    assert mgr.recent_colors[0] == "12AB34"

    mgr2 = PresetManager(storage_path=storage)
    assert mgr2.recent_colors[0] == "12AB34"
