# SPDX-License-Identifier: AGPL-3.0-or-later
"""Data models for RGB effects, action chains, timing defaults, and per-zone configurations."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from g7kbd_ui.models.constants import (
    DEFAULT_PERIOD_MS,
    DEFAULT_TEMPO,
    EFFECT_ALIAS_MAP,
    EFFECT_DEFINITIONS,
    MAX_ACTIONS_PER_ZONE,
    MAX_PERIOD_MS,
    MAX_TEMPO,
    MIN_PERIOD_MS,
    MIN_TEMPO,
    NAMED_COLORS,
)

HEX_COLOR_RE = re.compile(r"^[0-9A-Fa-f]{6}$")


def normalize_hex_color(value: str) -> str:
    """Normalize a color name or hex string (#RRGGBB / RRGGBB) to uppercase 6-char hex."""
    cleaned = value.strip().lstrip("#").lower()
    if cleaned == "off":
        return "000000"
    if cleaned in NAMED_COLORS:
        return NAMED_COLORS[cleaned].upper()
    if HEX_COLOR_RE.match(cleaned):
        return cleaned.upper()
    raise ValueError(f"Cor inválida: {value!r}. Use nome suportado ou código hexadecimal RRGGBB.")


def hex_to_rgb_tuple(hex_color: str) -> tuple[int, int, int]:
    norm = normalize_hex_color(hex_color)
    return int(norm[0:2], 16), int(norm[2:4], 16), int(norm[4:6], 16)


def rgb_tuple_to_hex(r: int, g: int, b: int) -> str:
    for ch in (r, g, b):
        if not (0 <= int(ch) <= 255):
            raise ValueError(f"Componente RGB fora do intervalo 0..255: {(r, g, b)}")
    return f"{int(r):02X}{int(g):02X}{int(b):02X}"


def brightness_to_dim(brightness_percent: int) -> int:
    """Convert user-facing brightness (0%=off .. 100%=max) to g7kbd dim (100=off .. 0=max)."""
    clamped = max(0, min(100, int(brightness_percent)))
    return 100 - clamped


def dim_to_brightness(dim_percent: int) -> int:
    """Convert g7kbd dim (0=max .. 100=off) to user-facing brightness (100%=max .. 0%=off)."""
    clamped = max(0, min(100, int(dim_percent)))
    return 100 - clamped


@dataclass
class TimingDefaults:
    """Global `--period` and `--tempo` invocation defaults."""

    period_ms: int = DEFAULT_PERIOD_MS
    tempo: int = DEFAULT_TEMPO

    def validate(self) -> None:
        if not (MIN_PERIOD_MS <= int(self.period_ms) <= MAX_PERIOD_MS):
            raise ValueError(
                f"Period deve estar entre {MIN_PERIOD_MS} e {MAX_PERIOD_MS} ms (recebido: {self.period_ms})."
            )
        if not (MIN_TEMPO <= int(self.tempo) <= MAX_TEMPO):
            raise ValueError(
                f"Tempo deve estar entre {MIN_TEMPO} e {MAX_TEMPO} (recebido: {self.tempo})."
            )

    def to_dict(self) -> dict[str, int]:
        return {"period_ms": int(self.period_ms), "tempo": int(self.tempo)}

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> TimingDefaults:
        if not data:
            return cls()
        return cls(
            period_ms=int(data.get("period_ms", DEFAULT_PERIOD_MS)),
            tempo=int(data.get("tempo", DEFAULT_TEMPO)),
        )


@dataclass
class EffectStep:
    """A single effect step inside a zone's effect chain."""

    effect: str = "color"
    colors: list[str] = field(default_factory=lambda: ["00BFFF"])
    period_ms: int = DEFAULT_PERIOD_MS
    tempo: int = DEFAULT_TEMPO

    def __post_init__(self) -> None:
        canonical = EFFECT_ALIAS_MAP.get(self.effect.strip().lower())
        if not canonical:
            raise ValueError(f"Efeito desconhecido: {self.effect!r}")
        self.effect = canonical
        defn = EFFECT_DEFINITIONS[self.effect]
        normalized = [normalize_hex_color(c) for c in self.colors]
        # Pad or trim colors to match exact required color count
        defaults = ["FF0000", "0000FF"]
        while len(normalized) < defn.color_count:
            normalized.append(defaults[len(normalized) % len(defaults)])
        self.colors = normalized[: defn.color_count]
        self.period_ms = int(self.period_ms)
        self.tempo = int(self.tempo)

    @property
    def definition(self):
        return EFFECT_DEFINITIONS[self.effect]

    @property
    def hardware_action_count(self) -> int:
        return self.definition.hardware_actions

    def validate(self) -> None:
        defn = self.definition
        if len(self.colors) != defn.color_count:
            raise ValueError(
                f"O efeito {self.effect!r} requer exatamente {defn.color_count} cor(es)."
            )
        for c in self.colors:
            normalize_hex_color(c)
        if defn.supports_timing:
            if not (MIN_PERIOD_MS <= self.period_ms <= MAX_PERIOD_MS):
                raise ValueError(
                    f"Período inválido ({self.period_ms} ms). Limites: {MIN_PERIOD_MS}..{MAX_PERIOD_MS} ms."
                )
            if not (MIN_TEMPO <= self.tempo <= MAX_TEMPO):
                raise ValueError(
                    f"Velocidade/tempo inválido ({self.tempo}). Limites: {MIN_TEMPO}..{MAX_TEMPO}."
                )

    def clone(self) -> EffectStep:
        return EffectStep(
            effect=self.effect,
            colors=list(self.colors),
            period_ms=self.period_ms,
            tempo=self.tempo,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "effect": self.effect,
            "colors": list(self.colors),
            "period_ms": self.period_ms,
            "tempo": self.tempo,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EffectStep:
        return cls(
            effect=str(data.get("effect", "color")),
            colors=[str(c) for c in data.get("colors", [])],
            period_ms=int(data.get("period_ms", DEFAULT_PERIOD_MS)),
            tempo=int(data.get("tempo", DEFAULT_TEMPO)),
        )


@dataclass
class ZoneConfig:
    """Effect chain configured for a single zone."""

    zone_index: int
    steps: list[EffectStep] = field(default_factory=lambda: [EffectStep("color", ["00BFFF"])])

    @property
    def total_hardware_actions(self) -> int:
        return sum(step.hardware_action_count for step in self.steps)

    @property
    def is_chained(self) -> bool:
        return len(self.steps) > 1

    def validate(self) -> None:
        if not self.steps:
            raise ValueError(f"A zona {self.zone_index} precisa ter pelo menos 1 efeito.")
        for step in self.steps:
            step.validate()
        total = self.total_hardware_actions
        if total > MAX_ACTIONS_PER_ZONE:
            raise ValueError(
                f"A zona {self.zone_index} excede o limite do controlador AW-ELC: "
                f"{total} ações configuradas (máximo suportado: {MAX_ACTIONS_PER_ZONE} ações por zona)."
            )

    def signature(self) -> tuple[Any, ...]:
        """Immutable structural key used to collapse identical zones (e.g. kb= or all=)."""
        return tuple(
            (
                s.effect,
                tuple(s.colors),
                s.period_ms if s.definition.supports_timing else DEFAULT_PERIOD_MS,
                s.tempo if s.definition.supports_timing else DEFAULT_TEMPO,
            )
            for s in self.steps
        )

    def clone(self) -> ZoneConfig:
        return ZoneConfig(
            zone_index=self.zone_index,
            steps=[s.clone() for s in self.steps],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "zone_index": self.zone_index,
            "steps": [s.to_dict() for s in self.steps],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ZoneConfig:
        steps_raw = data.get("steps") or [{"effect": "color", "colors": ["00BFFF"]}]
        return cls(
            zone_index=int(data["zone_index"]),
            steps=[EffectStep.from_dict(s) for s in steps_raw],
        )


@dataclass
class KeyboardLightingConfig:
    """Complete lighting configuration across active/selected keyboard zones."""

    zones: dict[int, ZoneConfig] = field(
        default_factory=lambda: {
            i: ZoneConfig(zone_index=i, steps=[EffectStep("rainbow", [])]) for i in range(4)
        }
    )
    defaults: TimingDefaults = field(default_factory=TimingDefaults)
    brightness_percent: int | None = None

    def validate(self, active_zones: set[int] | None = None) -> None:
        self.defaults.validate()
        target = active_zones if active_zones is not None else set(self.zones.keys())
        if not target:
            raise ValueError("Nenhuma zona selecionada para aplicar a configuração.")
        for z in sorted(target):
            if z not in self.zones:
                raise ValueError(f"Zona {z} ausente na configuração.")
            self.zones[z].validate()

    def clone(self) -> KeyboardLightingConfig:
        return KeyboardLightingConfig(
            zones={z: cfg.clone() for z, cfg in self.zones.items()},
            defaults=TimingDefaults(self.defaults.period_ms, self.defaults.tempo),
            brightness_percent=self.brightness_percent,
        )

    def summary_label(self) -> str:
        """Human-readable concise summary for Dashboard and Presets."""
        if not self.zones:
            return "Não configurado"
        sigs = {cfg.signature() for cfg in self.zones.values()}
        if len(sigs) == 1:
            first = next(iter(self.zones.values()))
            if len(first.steps) == 1:
                step = first.steps[0]
                defn = step.definition
                if step.colors:
                    colors_txt = " → ".join(f"#{c}" for c in step.colors)
                    return f"{defn.label_pt} ({colors_txt})"
                return defn.label_pt
            return f"Sequência encadeada ({len(first.steps)} etapas)"
        return "Configuração personalizada por zona"

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "zones": {str(z): cfg.to_dict() for z, cfg in sorted(self.zones.items())},
            "defaults": self.defaults.to_dict(),
        }
        if self.brightness_percent is not None:
            data["brightness_percent"] = int(self.brightness_percent)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> KeyboardLightingConfig:
        zones_raw = data.get("zones", {})
        zones: dict[int, ZoneConfig] = {}
        for k, v in zones_raw.items():
            idx = int(k)
            v_copy = dict(v)
            v_copy.setdefault("zone_index", idx)
            zones[idx] = ZoneConfig.from_dict(v_copy)
        if not zones:
            zones = {i: ZoneConfig(i, [EffectStep("rainbow", [])]) for i in range(4)}
        b_raw = data.get("brightness_percent")
        return cls(
            zones=zones,
            defaults=TimingDefaults.from_dict(data.get("defaults")),
            brightness_percent=int(b_raw) if b_raw is not None else None,
        )
