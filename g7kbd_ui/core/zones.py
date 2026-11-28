# SPDX-License-Identifier: AGPL-3.0-or-later
"""Zone selection and per-zone configuration state manager."""

from __future__ import annotations

from g7kbd_ui.models.constants import ZONE_GROUPS, ZONES_4
from g7kbd_ui.models.effects import EffectStep, KeyboardLightingConfig, ZoneConfig


class ZoneManager:
    """Manages keyboard zone selection ('all', 'kb', 'numpad', individual/multi) and updates."""

    def __init__(self, zone_count: int = 4) -> None:
        self._zone_count = max(1, int(zone_count))
        self._selected_zones: set[int] = set(range(self._zone_count))
        self._selection_mode: str = "all"

    @property
    def zone_count(self) -> int:
        return self._zone_count

    def set_zone_count(self, count: int, config: KeyboardLightingConfig | None = None) -> None:
        self._zone_count = max(1, int(count))
        valid = set(range(self._zone_count))
        self._selected_zones &= valid
        if not self._selected_zones:
            self._selected_zones = set(valid)
            self._selection_mode = "all"
        if config is not None:
            for idx in range(self._zone_count):
                if idx not in config.zones:
                    config.zones[idx] = ZoneConfig(idx, [EffectStep("color", ["00BFFF"])])

    @property
    def selected_zones(self) -> set[int]:
        return set(self._selected_zones)

    @property
    def selection_mode(self) -> str:
        return self._selection_mode

    def select_group(self, group_name: str) -> set[int]:
        key = group_name.strip().lower()
        if key == "all":
            self._selected_zones = set(range(self._zone_count))
            self._selection_mode = "all"
            return self.selected_zones
        if key not in ZONE_GROUPS:
            raise ValueError(f"Invalid zone group: {group_name!r}")
        indices = {z for z in ZONE_GROUPS[key] if z < self._zone_count}
        if not indices:
            indices = {0}
        self._selected_zones = indices
        self._selection_mode = key
        return self.selected_zones

    def select_single_zone(self, zone_index: int) -> set[int]:
        if not (0 <= zone_index < self._zone_count):
            raise ValueError(f"Zone index out of range 0..{self._zone_count - 1}: {zone_index}")
        self._selected_zones = {zone_index}
        if zone_index < len(ZONES_4):
            self._selection_mode = ZONES_4[zone_index].cli_name
        else:
            self._selection_mode = f"zone_{zone_index}"
        return self.selected_zones

    def toggle_zone(self, zone_index: int) -> set[int]:
        if not (0 <= zone_index < self._zone_count):
            raise ValueError(f"Zone index out of range 0..{self._zone_count - 1}: {zone_index}")
        if zone_index in self._selected_zones and len(self._selected_zones) > 1:
            self._selected_zones.remove(zone_index)
        else:
            self._selected_zones.add(zone_index)
        self._refresh_mode_label()
        return self.selected_zones

    def set_selected_zones(self, indices: set[int] | list[int]) -> set[int]:
        cleaned = {int(i) for i in indices if 0 <= int(i) < self._zone_count}
        if not cleaned:
            raise ValueError("At least one zone must remain selected.")
        self._selected_zones = cleaned
        self._refresh_mode_label()
        return self.selected_zones

    def _refresh_mode_label(self) -> None:
        all_set = set(range(self._zone_count))
        if self._selected_zones == all_set:
            self._selection_mode = "all"
        elif self._zone_count >= 4 and self._selected_zones == {0, 1, 2}:
            self._selection_mode = "kb"
        elif self._zone_count >= 4 and self._selected_zones == {3}:
            self._selection_mode = "numpad"
        elif len(self._selected_zones) == 1:
            idx = next(iter(self._selected_zones))
            self._selection_mode = ZONES_4[idx].cli_name if idx < len(ZONES_4) else str(idx)
        else:
            self._selection_mode = "custom"

    def selection_summary(self) -> str:
        from g7kbd_ui.i18n import tr

        if self._selection_mode == "all":
            return tr("Full Keyboard (All Zones)")
        if self._selection_mode == "kb":
            return tr("Main Keyboard (kb: Left + Middle + Right)")
        if self._selection_mode == "numpad":
            return tr("Numpad Only")
        names = []
        for idx in sorted(self._selected_zones):
            if idx < len(ZONES_4):
                names.append(ZONES_4[idx].short_label)
            else:
                names.append(tr("Zone {idx}", idx=idx))
        return " + ".join(names)

    def selection_summary_pt(self) -> str:
        return self.selection_summary()

    def apply_steps_to_selected(
        self,
        config: KeyboardLightingConfig,
        steps: list[EffectStep],
    ) -> None:
        """Update ONLY the currently selected zones without altering unselected zones."""
        for idx in sorted(self._selected_zones):
            config.zones[idx] = ZoneConfig(
                zone_index=idx,
                steps=[s.clone() for s in steps],
            )
            config.zones[idx].validate()

    def representative_zone_config(self, config: KeyboardLightingConfig) -> ZoneConfig:
        """Return the ZoneConfig of the first selected zone for populating the editor."""
        first = min(self._selected_zones) if self._selected_zones else 0
        if first not in config.zones:
            config.zones[first] = ZoneConfig(first, [EffectStep("color", ["00BFFF"])])
        return config.zones[first]
