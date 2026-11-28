# SPDX-License-Identifier: AGPL-3.0-or-later
"""Preset storage, built-in Dell G-Series presets, CRUD operations, and recent color history."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from g7kbd_ui.models.effects import (
    EffectStep,
    KeyboardLightingConfig,
    TimingDefaults,
    ZoneConfig,
    normalize_hex_color,
)


@dataclass
class Preset:
    id: str
    name: str
    description: str
    config: KeyboardLightingConfig
    builtin: bool = False
    tags: list[str] = field(default_factory=list)
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "builtin": self.builtin,
            "tags": list(self.tags),
            "updated_at": self.updated_at,
            "config": self.config.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Preset:
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex[:10]),
            name=str(data.get("name", "Preset Sem Nome")),
            description=str(data.get("description", "")),
            config=KeyboardLightingConfig.from_dict(data.get("config", {})),
            builtin=bool(data.get("builtin", False)),
            tags=[str(t) for t in data.get("tags", [])],
            updated_at=str(data.get("updated_at", "")),
        )


def build_builtin_presets() -> list[Preset]:
    """Curated factory presets showcasing single-color, multi-zone, morph, rainbow, and chained effects."""
    return [
        Preset(
            id="builtin-dell-g-blue",
            name="Dell G-Series Ice Blue",
            description="Azul ciano clássico dos teclados Dell G7 / G5 em todas as zonas.",
            builtin=True,
            tags=["Sólido", "Clássico"],
            config=KeyboardLightingConfig(
                zones={i: ZoneConfig(i, [EffectStep("color", ["00BFFF"])]) for i in range(4)},
                brightness_percent=100,
            ),
        ),
        Preset(
            id="builtin-rainbow-wave",
            name="Onda Arco-Íris (Rainbow)",
            description="Transição contínua das 7 cores defasada entre as 4 zonas do teclado.",
            builtin=True,
            tags=["Dinâmico", "4 Zonas"],
            config=KeyboardLightingConfig(
                zones={i: ZoneConfig(i, [EffectStep("rainbow", [], 1800, 250)]) for i in range(4)},
                defaults=TimingDefaults(1800, 250),
                brightness_percent=100,
            ),
        ),
        Preset(
            id="builtin-tactical-focus",
            name="Foco Tático (KB Branco + Numpad Pulso)",
            description="Teclado principal branco nítido para digitação e numpad pulsando em vermelho.",
            builtin=True,
            tags=["Por Zona", "Produtividade"],
            config=KeyboardLightingConfig(
                zones={
                    0: ZoneConfig(0, [EffectStep("color", ["FFFFFF"])]),
                    1: ZoneConfig(1, [EffectStep("color", ["FFFFFF"])]),
                    2: ZoneConfig(2, [EffectStep("color", ["FFFFFF"])]),
                    3: ZoneConfig(3, [EffectStep("pulse", ["FF0000"], 1200, 220)]),
                },
                brightness_percent=100,
            ),
        ),
        Preset(
            id="builtin-cyberpunk",
            name="Cyberpunk Neon",
            description="Transição Morph entre Magenta e Ciano nas zonas laterais com centro roxo pulsante.",
            builtin=True,
            tags=["Por Zona", "Morph"],
            config=KeyboardLightingConfig(
                zones={
                    0: ZoneConfig(0, [EffectStep("morph", ["FF00FF", "00FFFF"], 1600, 220)]),
                    1: ZoneConfig(1, [EffectStep("breathe", ["800080"], 2000, 200)]),
                    2: ZoneConfig(2, [EffectStep("morph", ["00FFFF", "FF00FF"], 1600, 220)]),
                    3: ZoneConfig(3, [EffectStep("color", ["FF69B4"])]),
                },
                brightness_percent=100,
            ),
        ),
        Preset(
            id="builtin-solar-chain",
            name="Chama Solar (Sequência Encadeada)",
            description=" Demonstração de chaining (+): Vermelho → Laranja → Amarelo → Vermelho no teclado principal e Numpad âmbar.",
            builtin=True,
            tags=["Encadeado", "Avançado"],
            config=KeyboardLightingConfig(
                zones={
                    0: ZoneConfig(
                        0,
                        [
                            EffectStep("morph", ["FF0000", "FF6600"], 1200, 230),
                            EffectStep("morph", ["FF6600", "FFFF00"], 1200, 230),
                            EffectStep("morph", ["FFFF00", "FF0000"], 1200, 230),
                        ],
                    ),
                    1: ZoneConfig(
                        1,
                        [
                            EffectStep("morph", ["FF0000", "FF6600"], 1200, 230),
                            EffectStep("morph", ["FF6600", "FFFF00"], 1200, 230),
                            EffectStep("morph", ["FFFF00", "FF0000"], 1200, 230),
                        ],
                    ),
                    2: ZoneConfig(
                        2,
                        [
                            EffectStep("morph", ["FF0000", "FF6600"], 1200, 230),
                            EffectStep("morph", ["FF6600", "FFFF00"], 1200, 230),
                            EffectStep("morph", ["FFFF00", "FF0000"], 1200, 230),
                        ],
                    ),
                    3: ZoneConfig(3, [EffectStep("color", ["FF6600"])]),
                },
                brightness_percent=100,
            ),
        ),
        Preset(
            id="builtin-night-coding",
            name="Modo Noturno Discreto",
            description="Âmbar suave com brilho reduzido a 35% para ambientes escuros.",
            builtin=True,
            tags=["Conforto Visual", "Noturno"],
            config=KeyboardLightingConfig(
                zones={i: ZoneConfig(i, [EffectStep("color", ["FF6600"])]) for i in range(4)},
                brightness_percent=35,
            ),
        ),
    ]


class PresetManager:
    """Manages built-in and user-saved presets plus recent color history in JSON."""

    MAX_RECENT_COLORS = 16

    def __init__(self, storage_path: Path | str | None = None) -> None:
        if storage_path is None:
            xdg = os.environ.get("XDG_CONFIG_HOME")
            base = Path(xdg) if xdg else (Path.home() / ".config")
            self.storage_path = base / "g7kbd-ui" / "presets.json"
        else:
            self.storage_path = Path(storage_path)

        self._builtin_presets: list[Preset] = build_builtin_presets()
        self._user_presets: list[Preset] = []
        self._recent_colors: list[str] = [
            "00BFFF",
            "FF0000",
            "00FF00",
            "0000FF",
            "FF6600",
            "800080",
            "FFFFFF",
            "FF00FF",
        ]
        self.load()

    def load(self) -> None:
        if not self.storage_path.is_file():
            return
        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return

        loaded_presets: list[Preset] = []
        for item in raw.get("user_presets", []):
            try:
                p = Preset.from_dict(item)
                p.builtin = False
                loaded_presets.append(p)
            except (ValueError, KeyError, TypeError):
                continue
        self._user_presets = loaded_presets

        recents: list[str] = []
        for c in raw.get("recent_colors", []):
            try:
                norm = normalize_hex_color(str(c))
                if norm not in recents:
                    recents.append(norm)
            except ValueError:
                continue
        if recents:
            self._recent_colors = recents[: self.MAX_RECENT_COLORS]

    def save(self) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "user_presets": [p.to_dict() for p in self._user_presets],
            "recent_colors": list(self._recent_colors),
        }
        tmp_path = self.storage_path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp_path.replace(self.storage_path)

    def all_presets(self) -> list[Preset]:
        return [*self._builtin_presets, *self._user_presets]

    def user_presets(self) -> list[Preset]:
        return list(self._user_presets)

    def builtin_presets(self) -> list[Preset]:
        return list(self._builtin_presets)

    def get_preset(self, preset_id: str) -> Preset | None:
        for p in self.all_presets():
            if p.id == preset_id:
                return p
        return None

    def create_preset(
        self,
        name: str,
        config: KeyboardLightingConfig,
        description: str = "",
        tags: list[str] | None = None,
    ) -> Preset:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("O nome do preset não pode estar vazio.")
        config.validate()
        preset = Preset(
            id=f"user-{uuid.uuid4().hex[:10]}",
            name=clean_name,
            description=description.strip(),
            config=config.clone(),
            builtin=False,
            tags=list(tags or ["Personalizado"]),
            updated_at=datetime.now().isoformat(timespec="seconds"),
        )
        self._user_presets.append(preset)
        self.save()
        return preset

    def update_preset(
        self,
        preset_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        config: KeyboardLightingConfig | None = None,
    ) -> Preset:
        for p in self._user_presets:
            if p.id == preset_id:
                if name is not None:
                    clean_name = name.strip()
                    if not clean_name:
                        raise ValueError("O nome do preset não pode estar vazio.")
                    p.name = clean_name
                if description is not None:
                    p.description = description.strip()
                if config is not None:
                    config.validate()
                    p.config = config.clone()
                p.updated_at = datetime.now().isoformat(timespec="seconds")
                self.save()
                return p
        raise ValueError("Apenas presets personalizados do usuário podem ser editados diretamente.")

    def delete_preset(self, preset_id: str) -> bool:
        for idx, p in enumerate(self._user_presets):
            if p.id == preset_id:
                del self._user_presets[idx]
                self.save()
                return True
        return False

    def export_preset_file(self, preset_id: str, target_path: Path | str) -> None:
        preset = self.get_preset(preset_id)
        if preset is None:
            raise ValueError(f"Preset não encontrado: {preset_id}")
        Path(target_path).write_text(
            json.dumps(preset.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def import_preset_file(self, source_path: Path | str) -> Preset:
        raw = json.loads(Path(source_path).read_text(encoding="utf-8"))
        imported = Preset.from_dict(raw)
        imported.id = f"user-{uuid.uuid4().hex[:10]}"
        imported.builtin = False
        imported.updated_at = datetime.now().isoformat(timespec="seconds")
        imported.config.validate()
        self._user_presets.append(imported)
        self.save()
        return imported

    @property
    def recent_colors(self) -> list[str]:
        return list(self._recent_colors)

    def record_color(self, hex_color: str) -> list[str]:
        norm = normalize_hex_color(hex_color)
        if norm in self._recent_colors:
            self._recent_colors.remove(norm)
        self._recent_colors.insert(0, norm)
        self._recent_colors = self._recent_colors[: self.MAX_RECENT_COLORS]
        self.save()
        return list(self._recent_colors)
