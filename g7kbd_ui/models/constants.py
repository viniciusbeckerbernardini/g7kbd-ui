# SPDX-License-Identifier: AGPL-3.0-or-later
"""Canonical hardware & CLI constants derived directly from g7kbd.py and docs/protocol.md."""

from __future__ import annotations

from dataclasses import dataclass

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
    label_pt: str
    short_label: str
    aliases: tuple[str, ...]


ZONES_4: tuple[ZoneDefinition, ...] = (
    ZoneDefinition(0, "left", "Zona Esquerda", "Esquerda", ("left", "l", "0")),
    ZoneDefinition(1, "middle", "Zona Central", "Central", ("middle", "mid", "m", "1")),
    ZoneDefinition(2, "right", "Zona Direita", "Direita", ("right", "r", "2")),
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
    label_pt: str
    description_pt: str
    color_count: int
    supports_timing: bool
    hardware_actions: int


EFFECT_DEFINITIONS: dict[str, EffectDefinition] = {
    "color": EffectDefinition(
        cli_name="color",
        aliases=("color", "solid", "c"),
        label_pt="Cor Sólida (Solid)",
        description_pt="Mantém uma cor estática contínua na zona selecionada.",
        color_count=1,
        supports_timing=False,
        hardware_actions=1,
    ),
    "pulse": EffectDefinition(
        cli_name="pulse",
        aliases=("pulse", "p"),
        label_pt="Pulso (Pulse)",
        description_pt="Pisca ciclicamente a cor escolhida com período e velocidade configuráveis.",
        color_count=1,
        supports_timing=True,
        hardware_actions=1,
    ),
    "morph": EffectDefinition(
        cli_name="morph",
        aliases=("morph",),
        label_pt="Transição (Morph)",
        description_pt="Faz transição suave contínua entre a cor inicial e a cor final.",
        color_count=2,
        supports_timing=True,
        hardware_actions=2,
    ),
    "breathe": EffectDefinition(
        cli_name="breathe",
        aliases=("breathe",),
        label_pt="Respiração (Breathe)",
        description_pt="Acende e apaga suavemente entre a cor escolhida e o estado apagado.",
        color_count=1,
        supports_timing=True,
        hardware_actions=2,
    ),
    "spectrum": EffectDefinition(
        cli_name="spectrum",
        aliases=("spectrum",),
        label_pt="Espectro (Spectrum)",
        description_pt="Percorre sincronizadamente as 7 cores do arco-íris (usa 7 ações por zona).",
        color_count=0,
        supports_timing=True,
        hardware_actions=7,
    ),
    "rainbow": EffectDefinition(
        cli_name="rainbow",
        aliases=("rainbow",),
        label_pt="Onda Arco-Íris (Rainbow)",
        description_pt="Percorre as 7 cores com defasagem entre zonas criando efeito de onda (7 ações).",
        color_count=0,
        supports_timing=True,
        hardware_actions=7,
    ),
    "off": EffectDefinition(
        cli_name="off",
        aliases=("off",),
        label_pt="Desligado (Off)",
        description_pt="Apaga completamente os LEDs da zona selecionada.",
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
    label_pt: str
    description_pt: str


POWER_SLOTS: tuple[PowerSlotDefinition, ...] = (
    PowerSlotDefinition(
        0x5B,
        "0x5B",
        "ac_sleep",
        "AC Sleep",
        "Conectado na tomada, sistema em suspensão (sleep).",
    ),
    PowerSlotDefinition(
        0x5C,
        "0x5C",
        "ac_charged",
        "AC Charged",
        "Conectado na tomada, bateria totalmente carregada.",
    ),
    PowerSlotDefinition(
        0x5D,
        "0x5D",
        "ac_charging",
        "AC Charging",
        "Conectado na tomada, carregando a bateria.",
    ),
    PowerSlotDefinition(
        0x5E,
        "0x5E",
        "dc_sleep",
        "DC Sleep",
        "Na bateria, sistema em suspensão (sleep).",
    ),
    PowerSlotDefinition(
        0x5F,
        "0x5F",
        "dc_on",
        "DC On",
        "Em uso normal na bateria.",
    ),
    PowerSlotDefinition(
        0x60,
        "0x60",
        "dc_low",
        "DC Low",
        "Alerta visual de bateria fraca.",
    ),
    PowerSlotDefinition(
        0x61,
        "0x61",
        "post_boot",
        "Post Boot",
        "Padrão pós-inicialização do controlador (BIOS/boot).",
    ),
)

POWER_SLOT_BY_ID: dict[int, PowerSlotDefinition] = {s.slot_id: s for s in POWER_SLOTS}

# Safe read-only raw query templates from docs/protocol.md
SAFE_RAW_TEMPLATES: tuple[tuple[str, str, str], ...] = (
    ("Consultar Firmware (0x20 0x00)", "03 20 00", "Retorna versão do firmware nos bytes 3..5."),
    ("Consultar Status (0x20 0x01)", "03 20 01", "Retorna byte de estado interno do controlador."),
    ("Consultar Plataforma e Zonas (0x20 0x02)", "03 20 02", "Bytes 3..4 = Platform ID, byte 5 = zonas."),
    ("Consultar Animações Salvas (0x20 0x03)", "03 20 03", "Bytes 3..4 = quantidade de animações gravadas."),
)

DANGEROUS_RAW_COMMANDS: dict[int, str] = {
    0xFF: "ERASE FLASH (0xFF) — Apaga a memória flash do controlador AW-ELC!",
}

SYSTEMD_UNITS: tuple[str, ...] = (
    "g7kbd.service",
    "g7kbd-resume.service",
    "g7kbd-hotkey.service",
)
