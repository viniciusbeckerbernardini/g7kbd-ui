# SPDX-License-Identifier: AGPL-3.0-or-later
"""Canonical hardware & CLI constants derived directly from g7kbd.py and docs/protocol.md."""

from __future__ import annotations

from dataclasses import dataclass

from g7kbd_ui.i18n import tr

VENDOR_ID = 0x187C
PRODUCT_IDS = (0x0550, 0x0551)

REPORT_SIZE = 33

# Timing defaults & bounds (g7kbd.py + docs/advanced.md + docs/protocol.md)
DEFAULT_PERIOD_MS = 2000
MIN_PERIOD_MS = 50
MAX_PERIOD_MS = 65535
SLIDER_MIN_PERIOD_MS = 100
SLIDER_MAX_PERIOD_MS = 10000

DEFAULT_TEMPO = 0xFA  # 250 (AWCC max tempo)
AWCC_MIN_TEMPO = 0x64  # 100 (AWCC typical lower bound)
AWCC_MAX_TEMPO = 0xFA  # 250 (AWCC typical upper bound)
MIN_TEMPO = 1
MAX_TEMPO = 65535

# Hardware action sequence limit per zone (~7 actions max per zone in AW-ELC)
MAX_ACTIONS_PER_ZONE = 7

# Brightness / Dimming (g7kbd dim: 0 = 100% brightness, 100 = off)
DIM_FULL_BRIGHTNESS = 0
DIM_MEDIUM_BRIGHTNESS = 50
DIM_OFF = 100
DEFAULT_HOTKEY_DIM_LEVELS = (0, 50, 100)

# Built-in named colors from g7kbd.py
NAMED_COLORS: dict[str, str] = {
    "red": "FF0000",
    "orange": "FF6600",
    "yellow": "FFFF00",
    "lime": "BFFF00",
    "green": "00FF00",
    "teal": "008080",
    "cyan": "00FFFF",
    "blue": "0000FF",
    "purple": "800080",
    "magenta": "FF00FF",
    "pink": "FF69B4",
    "white": "FFFFFF",
    "black": "000000",
}

RAINBOW_HEX: tuple[str, ...] = (
    "FF0000",
    "FFA500",
    "FFFF00",
    "008000",
    "00BFFF",
    "0000FF",
    "800080",
)


@dataclass(frozen=True)
class ZoneDefinition:
    index: int
    cli_name: str
    _label_key: str
    _short_key: str
    aliases: tuple[str, ...]

    @property
    def label(self) -> str:
        return tr(self._label_key)

    @property
    def label_pt(self) -> str:
        return self.label

    @property
    def short_label(self) -> str:
        return tr(self._short_key)


ZONES_4: tuple[ZoneDefinition, ...] = (
    ZoneDefinition(0, "left", "Left Zone", "Left", ("left", "l", "0")),
    ZoneDefinition(1, "middle", "Middle Zone", "Middle", ("middle", "mid", "m", "1")),
    ZoneDefinition(2, "right", "Right Zone", "Right", ("right", "r", "2")),
    ZoneDefinition(3, "numpad", "Numpad", "Numpad", ("numpad", "num", "n", "3")),
)

ZONE_GROUPS: dict[str, tuple[int, ...]] = {
    "all": (0, 1, 2, 3),
    "kb": (0, 1, 2),
    "numpad": (3,),
    "left": (0,),
    "middle": (1,),
    "right": (2,),
}


@dataclass(frozen=True)
class EffectDefinition:
    cli_name: str
    aliases: tuple[str, ...]
    _label_key: str
    _desc_key: str
    color_count: int
    supports_timing: bool
    hardware_actions: int

    @property
    def label(self) -> str:
        return tr(self._label_key)

    @property
    def label_pt(self) -> str:
        return self.label

    @property
    def description(self) -> str:
        return tr(self._desc_key)

    @property
    def description_pt(self) -> str:
        return self.description


EFFECT_DEFINITIONS: dict[str, EffectDefinition] = {
    "color": EffectDefinition(
        cli_name="color",
        aliases=("color", "solid", "c"),
        _label_key="Solid Color",
        _desc_key="Keeps a continuous static color on the selected zone.",
        color_count=1,
        supports_timing=False,
        hardware_actions=1,
    ),
    "pulse": EffectDefinition(
        cli_name="pulse",
        aliases=("pulse", "p"),
        _label_key="Pulse",
        _desc_key="Cyclically flashes the chosen color with configurable period and speed.",
        color_count=1,
        supports_timing=True,
        hardware_actions=1,
    ),
    "morph": EffectDefinition(
        cli_name="morph",
        aliases=("morph",),
        _label_key="Morph",
        _desc_key="Smoothly transitions back and forth between the start and end colors.",
        color_count=2,
        supports_timing=True,
        hardware_actions=2,
    ),
    "breathe": EffectDefinition(
        cli_name="breathe",
        aliases=("breathe",),
        _label_key="Breathe",
        _desc_key="Smoothly fades in and out between the chosen color and off.",
        color_count=1,
        supports_timing=True,
        hardware_actions=2,
    ),
    "spectrum": EffectDefinition(
        cli_name="spectrum",
        aliases=("spectrum",),
        _label_key="Spectrum",
        _desc_key="Cycles through all 7 rainbow colors in sync across zones (uses 7 actions/zone).",
        color_count=0,
        supports_timing=True,
        hardware_actions=7,
    ),
    "rainbow": EffectDefinition(
        cli_name="rainbow",
        aliases=("rainbow",),
        _label_key="Rainbow Wave",
        _desc_key="Cycles through 7 colors phase-shifted across zones for a wave effect (7 actions).",
        color_count=0,
        supports_timing=True,
        hardware_actions=7,
    ),
    "off": EffectDefinition(
        cli_name="off",
        aliases=("off",),
        _label_key="Off",
        _desc_key="Turns off all LEDs in the selected zone.",
        color_count=0,
        supports_timing=False,
        hardware_actions=1,
    ),
}

EFFECT_ALIAS_MAP: dict[str, str] = {
    alias: canonical
    for canonical, defn in EFFECT_DEFINITIONS.items()
    for alias in defn.aliases
}


@dataclass(frozen=True)
class PowerSlotDefinition:
    slot_id: int
    hex_code: str
    key: str
    label_en: str
    _desc_key: str

    @property
    def label(self) -> str:
        return self.label_en

    @property
    def label_pt(self) -> str:
        return self.label_en

    @property
    def description(self) -> str:
        return tr(self._desc_key)

    @property
    def description_pt(self) -> str:
        return self.description


POWER_SLOTS: tuple[PowerSlotDefinition, ...] = (
    PowerSlotDefinition(
        0x5B,
        "0x5B",
        "ac_sleep",
        "AC Sleep",
        "Plugged into AC power, system suspended (sleep).",
    ),
    PowerSlotDefinition(
        0x5C,
        "0x5C",
        "ac_charged",
        "AC Charged",
        "Plugged into AC power, battery fully charged.",
    ),
    PowerSlotDefinition(
        0x5D,
        "0x5D",
        "ac_charging",
        "AC Charging",
        "Plugged into AC power, battery charging.",
    ),
    PowerSlotDefinition(
        0x5E,
        "0x5E",
        "dc_sleep",
        "DC Sleep",
        "Running on battery, system suspended (sleep).",
    ),
    PowerSlotDefinition(
        0x5F,
        "0x5F",
        "dc_on",
        "DC On",
        "Normal operation on battery power.",
    ),
    PowerSlotDefinition(
        0x60,
        "0x60",
        "dc_low",
        "DC Low",
        "Visual low-battery warning state.",
    ),
    PowerSlotDefinition(
        0x61,
        "0x61",
        "post_boot",
        "Post Boot",
        "Controller post-initialization default (BIOS/boot).",
    ),
)

POWER_SLOT_BY_ID: dict[int, PowerSlotDefinition] = {s.slot_id: s for s in POWER_SLOTS}

# Safe read-only raw query templates from docs/protocol.md (msgid tuples translated on display)
SAFE_RAW_TEMPLATES: tuple[tuple[str, str, str], ...] = (
    ("Query Firmware (0x20 0x00)", "03 20 00", "Returns firmware version in bytes 3..5."),
    ("Query Status (0x20 0x01)", "03 20 01", "Returns controller internal state byte."),
    ("Query Platform & Zones (0x20 0x02)", "03 20 02", "Bytes 3..4 = Platform ID, byte 5 = zone count."),
    ("Query Stored Animations (0x20 0x03)", "03 20 03", "Bytes 3..4 = number of animations stored in flash."),
)

DANGEROUS_RAW_COMMANDS: dict[int, str] = {
    0xFF: "ERASE FLASH (0xFF) — Erases the AW-ELC controller internal flash memory!",
}

SYSTEMD_UNITS: tuple[str, ...] = (
    "g7kbd.service",
    "g7kbd-resume.service",
    "g7kbd-hotkey.service",
)
