# SPDX-License-Identifier: AGPL-3.0-or-later
"""Data models for g7kbd-ui."""

from g7kbd_ui.models.constants import (
    DEFAULT_PERIOD_MS,
    DEFAULT_TEMPO,
    EFFECT_DEFINITIONS,
    MAX_ACTIONS_PER_ZONE,
    NAMED_COLORS,
    POWER_SLOTS,
    ZONES_4,
)
from g7kbd_ui.models.device import (
    CliErrorKind,
    ConnectionState,
    DeviceInfo,
    DiagnosticReport,
    ExecutionResult,
    HidrawDeviceNode,
    ServiceUnitStatus,
)
from g7kbd_ui.models.effects import (
    EffectStep,
    KeyboardLightingConfig,
    TimingDefaults,
    ZoneConfig,
    brightness_to_dim,
    dim_to_brightness,
    hex_to_rgb_tuple,
    normalize_hex_color,
    rgb_tuple_to_hex,
)

__all__ = [
    "CliErrorKind",
    "ConnectionState",
    "DEFAULT_PERIOD_MS",
    "DEFAULT_TEMPO",
    "DeviceInfo",
    "DiagnosticReport",
    "EFFECT_DEFINITIONS",
    "EffectStep",
    "ExecutionResult",
    "HidrawDeviceNode",
    "KeyboardLightingConfig",
    "MAX_ACTIONS_PER_ZONE",
    "NAMED_COLORS",
    "POWER_SLOTS",
    "ServiceUnitStatus",
    "TimingDefaults",
    "ZONES_4",
    "ZoneConfig",
    "brightness_to_dim",
    "dim_to_brightness",
    "hex_to_rgb_tuple",
    "normalize_hex_color",
    "rgb_tuple_to_hex",
]
