# SPDX-License-Identifier: AGPL-3.0-or-later
"""Effect metadata, hardware action expansion, and live visual preview color sampler."""

from __future__ import annotations

import math

from g7kbd_ui.models.constants import (
    AWCC_MAX_TEMPO,
    AWCC_MIN_TEMPO,
    DEFAULT_PERIOD_MS,
    DEFAULT_TEMPO,
    EFFECT_DEFINITIONS,
    EffectDefinition,
    RAINBOW_HEX,
)
from g7kbd_ui.models.effects import EffectStep, ZoneConfig, hex_to_rgb_tuple


def _lerp_rgb(
    c1: tuple[int, int, int], c2: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
    )


def _scale_rgb(c: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    factor = max(0.0, min(1.0, factor))
    return (
        int(round(c[0] * factor)),
        int(round(c[1] * factor)),
        int(round(c[2] * factor)),
    )


class EffectManager:
    """Provides effect rules and accurate animated preview sampling for UI rendering."""

    @staticmethod
    def list_effects() -> list[EffectDefinition]:
        return list(EFFECT_DEFINITIONS.values())

    @staticmethod
    def get_definition(effect_name: str) -> EffectDefinition:
        return EFFECT_DEFINITIONS[effect_name]

    @staticmethod
    def color_field_labels(effect_name: str) -> list[str]:
        defn = EFFECT_DEFINITIONS[effect_name]
        if defn.color_count == 0:
            return []
        if defn.color_count == 1:
            return ["Cor do Efeito"]
        return ["Cor Inicial", "Cor Final"]

    @staticmethod
    def expand_step_segments(
        step: EffectStep, zone_index: int = 0
    ) -> list[tuple[str, tuple[int, int, int], tuple[int, int, int], int, int]]:
        """Expand an EffectStep into animation segments: (kind, start_rgb, end_rgb, duration_ms, tempo)."""
        eff = step.effect
        p = max(120, int(step.period_ms))
        t = max(1, int(step.tempo))

        if eff == "color":
            rgb = hex_to_rgb_tuple(step.colors[0])
            return [("hold", rgb, rgb, DEFAULT_PERIOD_MS, DEFAULT_TEMPO)]

        if eff == "off":
            return [("hold", (0, 0, 0), (0, 0, 0), DEFAULT_PERIOD_MS, DEFAULT_TEMPO)]

        if eff == "pulse":
            rgb = hex_to_rgb_tuple(step.colors[0])
            return [("pulse", rgb, (0, 0, 0), p, t)]

        if eff == "morph":
            c1 = hex_to_rgb_tuple(step.colors[0])
            c2 = hex_to_rgb_tuple(step.colors[1])
            return [("morph", c1, c2, p, t), ("morph", c2, c1, p, t)]

        if eff == "breathe":
            c1 = hex_to_rgb_tuple(step.colors[0])
            return [("morph", (0, 0, 0), c1, p, t), ("morph", c1, (0, 0, 0), p, t)]

        if eff in ("spectrum", "rainbow"):
            seq = list(RAINBOW_HEX)
            if eff == "rainbow" and zone_index:
                shift = zone_index % len(seq)
                seq = seq[-shift:] + seq[:-shift]
            rgbs = [hex_to_rgb_tuple(h) for h in seq]
            segs = []
            for idx, cur in enumerate(rgbs):
                nxt = rgbs[(idx + 1) % len(rgbs)]
                segs.append(("morph", cur, nxt, p, t))
            return segs

        return [("hold", (0, 191, 255), (0, 191, 255), DEFAULT_PERIOD_MS, DEFAULT_TEMPO)]

    @classmethod
    def sample_zone_rgb(
        cls,
        zone_cfg: ZoneConfig,
        elapsed_ms: float,
        brightness_percent: int = 100,
    ) -> tuple[int, int, int]:
        """Compute instantaneous (R, G, B) for a zone at `elapsed_ms` for live preview."""
        if brightness_percent <= 0 or not zone_cfg.steps:
            return (0, 0, 0)

        segments: list[tuple[str, tuple[int, int, int], tuple[int, int, int], int, int]] = []
        for step in zone_cfg.steps:
            segments.extend(cls.expand_step_segments(step, zone_index=zone_cfg.zone_index))

        # Fast path for single static color
        if len(segments) == 1 and segments[0][0] == "hold":
            return _scale_rgb(segments[0][1], brightness_percent / 100.0)

        total_ms = sum(seg[3] for seg in segments)
        if total_ms <= 0:
            return _scale_rgb(segments[0][1], brightness_percent / 100.0)

        pos = elapsed_ms % total_ms
        acc = 0.0
        chosen = segments[-1]
        local_t = 0.0
        for seg in segments:
            dur = float(seg[3])
            if pos < acc + dur:
                chosen = seg
                local_t = (pos - acc) / dur if dur > 0 else 0.0
                break
            acc += dur

        kind, start_rgb, end_rgb, _dur, tempo = chosen
        # Tempo shapes how briskly the transition completes within the period
        tempo_norm = max(0.35, min(1.8, tempo / float(AWCC_MAX_TEMPO)))
        if tempo < AWCC_MIN_TEMPO:
            tempo_norm = max(0.25, tempo / float(AWCC_MAX_TEMPO))

        if kind == "hold":
            rgb = start_rgb
        elif kind == "pulse":
            # Crisp pulse envelope modulated by tempo
            wave = 0.5 * (1.0 + math.cos(2.0 * math.pi * local_t))
            shaped = pow(wave, 1.0 / tempo_norm)
            rgb = _scale_rgb(start_rgb, shaped)
        else:
            # Smooth morph transition; higher tempo reaches target color faster in the period
            progress = min(1.0, local_t * (0.65 + 0.65 * tempo_norm))
            smooth = 0.5 - 0.5 * math.cos(math.pi * progress)
            rgb = _lerp_rgb(start_rgb, end_rgb, smooth)

        return _scale_rgb(rgb, brightness_percent / 100.0)
