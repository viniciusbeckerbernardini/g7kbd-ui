# SPDX-License-Identifier: AGPL-3.0-or-later
"""Centralized builder and parser for g7kbd CLI arguments and /etc/g7kbd.conf specs.

All CLI argument generation and validation in the application goes through this module.
Commands are always returned as `list[str]` tokens for safe subprocess execution without a shell.
"""

from __future__ import annotations

import re
import shlex

from g7kbd_ui.models.constants import (
    DANGEROUS_RAW_COMMANDS,
    DEFAULT_PERIOD_MS,
    DEFAULT_TEMPO,
    EFFECT_ALIAS_MAP,
    EFFECT_DEFINITIONS,
    POWER_SLOT_BY_ID,
    REPORT_SIZE,
    ZONES_4,
)
from g7kbd_ui.models.effects import (
    EffectStep,
    KeyboardLightingConfig,
    TimingDefaults,
    ZoneConfig,
    brightness_to_dim,
    normalize_hex_color,
)

ZONE_TOKEN_MAP: dict[str, list[int] | None] = {
    "left": [0],
    "l": [0],
    "0": [0],
    "middle": [1],
    "mid": [1],
    "m": [1],
    "1": [1],
    "right": [2],
    "r": [2],
    "2": [2],
    "numpad": [3],
    "num": [3],
    "n": [3],
    "3": [3],
    "kb": [0, 1, 2],
    "all": None,
}

HEX_BYTE_TOKEN_RE = re.compile(r"^(?:0x)?([0-9A-Fa-f]{1,2})$")


class DangerousCommandError(ValueError):
    """Raised when a raw packet invokes a destructive command (such as 0xFF Erase Flash)."""


class CommandBuilder:
    """Builds validated `g7kbd` argument lists (excluding the executable prefix)."""

    @staticmethod
    def build_global_flags(
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
    ) -> list[str]:
        flags: list[str] = []
        if device_override and device_override.strip():
            path = device_override.strip()
            if not path.startswith("/dev/"):
                raise ValueError(f"Caminho de dispositivo inválido: {path!r} (esperado /dev/hidrawN).")
            flags.extend(["-d", path])
        if verbose:
            flags.append("-v")
        if dry_run:
            flags.append("--dry-run")
        return flags

    @staticmethod
    def serialize_step(step: EffectStep, defaults: TimingDefaults) -> str:
        """Serialize a single EffectStep into g7kbd's `effect[:colors][:period[:tempo]]` syntax."""
        step.validate()
        defn = step.definition
        parts: list[str] = [step.effect]

        for c in step.colors:
            parts.append(normalize_hex_color(c).lower())

        if defn.supports_timing:
            include_tempo = step.tempo != defaults.tempo
            include_period = include_tempo or (step.period_ms != defaults.period_ms)
            if include_period:
                parts.append(str(int(step.period_ms)))
            if include_tempo:
                parts.append(str(int(step.tempo)))

        return ":".join(parts)

    @classmethod
    def serialize_zone_chain(cls, zone_cfg: ZoneConfig, defaults: TimingDefaults) -> str:
        zone_cfg.validate()
        return "+".join(cls.serialize_step(s, defaults) for s in zone_cfg.steps)

    @staticmethod
    def _zone_cli_name(zone_index: int) -> str:
        if 0 <= zone_index < len(ZONES_4):
            return ZONES_4[zone_index].cli_name
        return str(zone_index)

    @classmethod
    def build_spec_tokens(
        cls,
        config: KeyboardLightingConfig,
        active_zones: set[int] | None = None,
        total_zones: int = 4,
    ) -> list[str]:
        """Build minimal, canonical `<zone>=<spec>` tokens for `g7kbd set`."""
        targets = set(config.zones.keys()) if active_zones is None else set(active_zones)
        config.validate(active_zones=targets)

        ordered = sorted(targets)
        all_zone_set = set(range(total_zones))

        # Collapse `all=...` when all zones are targeted and share identical chains
        if targets == all_zone_set and len(ordered) > 0:
            sigs = {config.zones[z].signature() for z in ordered}
            if len(sigs) == 1:
                chain_str = cls.serialize_zone_chain(config.zones[ordered[0]], config.defaults)
                return [f"all={chain_str}"]

        tokens: list[str] = []
        remaining = list(ordered)

        # Collapse `kb=...` when zones 0, 1, 2 are all targeted and share identical chains
        if total_zones >= 4 and {0, 1, 2}.issubset(targets):
            kb_sigs = {config.zones[z].signature() for z in (0, 1, 2)}
            if len(kb_sigs) == 1:
                chain_str = cls.serialize_zone_chain(config.zones[0], config.defaults)
                tokens.append(f"kb={chain_str}")
                remaining = [z for z in remaining if z not in (0, 1, 2)]

        for z in remaining:
            z_name = cls._zone_cli_name(z)
            chain_str = cls.serialize_zone_chain(config.zones[z], config.defaults)
            tokens.append(f"{z_name}={chain_str}")

        return tokens

    @classmethod
    def build_set_args(
        cls,
        config: KeyboardLightingConfig,
        active_zones: set[int] | None = None,
        total_zones: int = 4,
        save: bool = False,
        slot: int | None = None,
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
    ) -> list[str]:
        if save and slot is not None:
            raise ValueError("Não é possível combinar --save e --slot no mesmo comando.")
        if slot is not None and slot not in POWER_SLOT_BY_ID:
            valid_hex = ", ".join(s.hex_code for s in POWER_SLOT_BY_ID.values())
            raise ValueError(f"Slot de energia inválido: {hex(slot)} (válidos: {valid_hex}).")

        argv = cls.build_global_flags(device_override, verbose, dry_run)
        argv.append("set")

        if config.defaults.period_ms != DEFAULT_PERIOD_MS:
            argv.extend(["--period", str(int(config.defaults.period_ms))])
        if config.defaults.tempo != DEFAULT_TEMPO:
            argv.extend(["--tempo", str(int(config.defaults.tempo))])
        if save:
            argv.append("--save")
        if slot is not None:
            argv.extend(["--slot", f"0x{slot:02X}"])

        specs = cls.build_spec_tokens(config, active_zones=active_zones, total_zones=total_zones)
        argv.extend(specs)
        return argv

    @classmethod
    def build_dim_args(
        cls,
        *,
        brightness_percent: int | None = None,
        dim_percent: int | None = None,
        zones: set[int] | None = None,
        total_zones: int = 4,
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
    ) -> list[str]:
        if (brightness_percent is None) == (dim_percent is None):
            raise ValueError("Informe exatamente um entre brightness_percent ou dim_percent.")
        if brightness_percent is not None:
            if not (0 <= int(brightness_percent) <= 100):
                raise ValueError(f"Brilho fora do intervalo 0..100%: {brightness_percent}")
            computed_dim = brightness_to_dim(brightness_percent)
        else:
            assert dim_percent is not None
            if not (0 <= int(dim_percent) <= 100):
                raise ValueError(f"Dim fora do intervalo 0..100%: {dim_percent}")
            computed_dim = int(dim_percent)

        argv = cls.build_global_flags(device_override, verbose, dry_run)
        argv.extend(["dim", str(computed_dim)])

        all_set = set(range(total_zones))
        if zones is not None and zones != all_set:
            if not zones:
                raise ValueError("Nenhuma zona selecionada para ajuste de brilho.")
            if total_zones >= 4 and zones == {0, 1, 2}:
                zone_arg = "kb"
            elif total_zones >= 4 and zones == {3}:
                zone_arg = "numpad"
            else:
                zone_arg = ",".join(cls._zone_cli_name(z) for z in sorted(zones))
            argv.extend(["-z", zone_arg])

        return argv

    @classmethod
    def build_status_args(
        cls,
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
    ) -> list[str]:
        argv = cls.build_global_flags(device_override, verbose, dry_run)
        argv.append("status")
        return argv

    @classmethod
    def build_reset_args(
        cls,
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
    ) -> list[str]:
        argv = cls.build_global_flags(device_override, verbose, dry_run)
        argv.append("reset")
        return argv

    @classmethod
    def parse_raw_hex_bytes(
        cls,
        raw_text: str,
        allow_dangerous: bool = False,
    ) -> list[int]:
        cleaned = raw_text.replace(",", " ").strip()
        if not cleaned:
            raise ValueError("Informe ao menos 1 byte hexadecimal (ex.: 03 20 00).")

        tokens = cleaned.split()
        # Also support continuous hex strings without spaces if even-length (e.g. "032000")
        if len(tokens) == 1 and len(tokens[0]) > 2 and not tokens[0].lower().startswith("0x"):
            single = tokens[0]
            if len(single) % 2 != 0 or not re.fullmatch(r"[0-9A-Fa-f]+", single):
                raise ValueError(
                    f"Sequência hexadecimal inválida: {raw_text!r}. Separe os bytes com espaço (ex.: 03 20 00)."
                )
            tokens = [single[i : i + 2] for i in range(0, len(single), 2)]

        parsed: list[int] = []
        for tok in tokens:
            m = HEX_BYTE_TOKEN_RE.match(tok)
            if not m:
                raise ValueError(f"Byte hexadecimal inválido: {tok!r} (esperado 00..FF).")
            parsed.append(int(m.group(1), 16))

        if len(parsed) > REPORT_SIZE:
            raise ValueError(
                f"Pacote excede o tamanho máximo de {REPORT_SIZE} bytes ({len(parsed)} bytes informados)."
            )

        if parsed[0] != 0x03:
            raise ValueError(
                f"O primeiro byte do protocolo AW-ELC deve ser 0x03 (recebido: 0x{parsed[0]:02X})."
            )

        if len(parsed) >= 2 and parsed[1] in DANGEROUS_RAW_COMMANDS and not allow_dangerous:
            desc = DANGEROUS_RAW_COMMANDS[parsed[1]]
            raise DangerousCommandError(f"Comando bloqueado por segurança: {desc}")

        return parsed

    @classmethod
    def build_raw_args(
        cls,
        raw_text: str,
        allow_dangerous: bool = False,
        device_override: str | None = None,
        verbose: bool = False,
        dry_run: bool = False,
    ) -> list[str]:
        byte_list = cls.parse_raw_hex_bytes(raw_text, allow_dangerous=allow_dangerous)
        argv = cls.build_global_flags(device_override, verbose, dry_run)
        argv.append("raw")
        argv.extend(f"{b:02x}" for b in byte_list)
        return argv

    @classmethod
    def format_systemd_conf_args(
        cls,
        config: KeyboardLightingConfig,
        active_zones: set[int] | None = None,
        total_zones: int = 4,
    ) -> str:
        """Format clean `ARGS` string for `/etc/g7kbd.conf` (no `--save` or `--slot`)."""
        argv = cls.build_set_args(
            config,
            active_zones=active_zones,
            total_zones=total_zones,
            save=False,
            slot=None,
        )
        # Drop leading 'set' if desired or keep explicit 'set' — `g7kbd set ...` is 100% explicit & valid!
        if argv and argv[0] == "set":
            argv = argv[1:]
        return " ".join(argv)


class SpecParser:
    """Parses CLI spec strings (such as `ARGS` in `/etc/g7kbd.conf`) into `KeyboardLightingConfig`."""

    @staticmethod
    def _is_color(token: str) -> bool:
        try:
            normalize_hex_color(token)
            return True
        except ValueError:
            return False

    @classmethod
    def parse_chain(cls, spec: str, defaults: TimingDefaults) -> list[EffectStep]:
        steps: list[EffectStep] = []
        for part in spec.split("+"):
            fields = part.split(":")
            raw_name = fields[0].strip().lower()
            canonical = EFFECT_ALIAS_MAP.get(raw_name)
            if canonical is None:
                # Bare color shorthand -> solid color
                hex_c = normalize_hex_color(fields[0])
                steps.append(EffectStep("color", [hex_c], defaults.period_ms, defaults.tempo))
                continue

            defn = EFFECT_DEFINITIONS[canonical]
            args = fields[1:]
            if len(args) < defn.color_count:
                raise ValueError(
                    f"O efeito {canonical!r} requer {defn.color_count} cor(es) em {part!r}."
                )
            colors = [normalize_hex_color(a) for a in args[: defn.color_count]]
            nums = [int(a) for a in args[defn.color_count :]]
            period = nums[0] if len(nums) > 0 else defaults.period_ms
            tempo = nums[1] if len(nums) > 1 else defaults.tempo
            steps.append(EffectStep(canonical, colors, period, tempo))
        return steps

    @classmethod
    def parse_args_string(cls, args_str: str, total_zones: int = 4) -> KeyboardLightingConfig:
        tokens = shlex.split(args_str.strip())
        return cls.parse_tokens(tokens, total_zones=total_zones)

    @classmethod
    def parse_tokens(cls, tokens: list[str], total_zones: int = 4) -> KeyboardLightingConfig:
        if not tokens:
            raise ValueError("Especificação vazia.")

        period = DEFAULT_PERIOD_MS
        tempo = DEFAULT_TEMPO
        spec_tokens: list[str] = []

        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok == "set":
                i += 1
                continue
            if tok == "--period" and i + 1 < len(tokens):
                period = int(tokens[i + 1])
                i += 2
                continue
            if tok == "--tempo" and i + 1 < len(tokens):
                tempo = int(tokens[i + 1])
                i += 2
                continue
            if tok in ("-d", "--device", "--slot") and i + 1 < len(tokens):
                i += 2
                continue
            if tok in ("-v", "--verbose", "--dry-run", "--save"):
                i += 1
                continue
            spec_tokens.append(tok)
            i += 1

        if not spec_tokens:
            raise ValueError("Nenhuma especificação de efeito encontrada nos argumentos.")

        defaults = TimingDefaults(period_ms=period, tempo=tempo)
        all_zones = list(range(total_zones))
        zones_cfg: dict[int, ZoneConfig] = {}

        bare = all("=" not in s for s in spec_tokens)
        if bare and len(spec_tokens) > 1 and all(cls._is_color(s) for s in spec_tokens):
            if len(spec_tokens) > total_zones:
                raise ValueError(
                    f"Foram informadas {len(spec_tokens)} cores posicionais, mas há apenas {total_zones} zonas."
                )
            for idx, s in enumerate(spec_tokens):
                zones_cfg[idx] = ZoneConfig(
                    idx, [EffectStep("color", [normalize_hex_color(s)], period, tempo)]
                )
        else:
            for s in spec_tokens:
                if "=" in s:
                    z_part, chain_part = s.split("=", 1)
                    z_key = z_part.strip().lower()
                    if z_key not in ZONE_TOKEN_MAP:
                        raise ValueError(f"Zona desconhecida: {z_part!r}")
                    mapped = ZONE_TOKEN_MAP[z_key]
                    target_zones = list(all_zones) if mapped is None else [z for z in mapped if z < total_zones]
                else:
                    target_zones = list(all_zones)
                    chain_part = s

                steps = cls.parse_chain(chain_part, defaults)
                for z in target_zones:
                    zones_cfg[z] = ZoneConfig(z, [st.clone() for st in steps])

        # Fill untouched zones with 'off' only if missing so config stays complete for 4-zone UI
        for z in all_zones:
            if z not in zones_cfg:
                zones_cfg[z] = ZoneConfig(z, [EffectStep("off", [])])

        cfg = KeyboardLightingConfig(zones=zones_cfg, defaults=defaults)
        cfg.validate(active_zones=set(zones_cfg.keys()))
        return cfg
