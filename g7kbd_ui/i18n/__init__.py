# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lightweight, zero-dependency internationalization (i18n) engine for g7kbd-ui."""

from __future__ import annotations

import json
import locale
import os
from collections.abc import Callable
from pathlib import Path

from g7kbd_ui.i18n.es import CATALOG_ES
from g7kbd_ui.i18n.pt_br import CATALOG_PT_BR

SUPPORTED_LANGUAGES: dict[str, str] = {
    "auto": "Auto (System)",
    "en": "English",
    "pt_BR": "Português (Brasil)",
    "es": "Español",
}

_CATALOGS: dict[str, dict[str, str]] = {
    "en": {},
    "pt_BR": CATALOG_PT_BR,
    "es": CATALOG_ES,
}


def normalize_locale_code(raw_code: str | None) -> str:
    """Normalize POSIX/BCP-47 locale strings (e.g. 'pt_BR.UTF-8', 'pt', 'es_ES') to a supported catalog key."""
    if not raw_code:
        return "en"
    cleaned = raw_code.strip().split(".")[0].split("@")[0].replace("-", "_")
    low = cleaned.lower()
    if low == "auto":
        return "auto"
    if low.startswith("pt"):
        return "pt_BR"
    if low.startswith("es"):
        return "es"
    if low.startswith("en"):
        return "en"
    return "en"


def detect_system_locale() -> str:
    """Detect active OS locale from standard POSIX environment variables or Python locale."""
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        val = os.environ.get(env_key, "").strip()
        if val and val.upper() not in ("C", "POSIX"):
            first = val.split(":")[0]
            return normalize_locale_code(first)
    try:
        loc, _enc = locale.getlocale()
        if loc:
            return normalize_locale_code(loc)
    except Exception:
        pass
    return "en"


class I18nManager:
    """Manages active language, user preference persistence, and string translation."""

    def __init__(self, settings_path: Path | str | None = None) -> None:
        self._explicit_path = Path(settings_path) if settings_path else None
        self._preference: str = "auto"
        self._override_lang: str | None = None
        self._listeners: list[Callable[[str], None]] = []
        self.load_preference()

    @property
    def settings_path(self) -> Path:
        if self._explicit_path is not None:
            return self._explicit_path
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg else (Path.home() / ".config")
        return base / "g7kbd-ui" / "settings.json"

    def load_preference(self) -> str:
        path = self.settings_path
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                pref = str(data.get("language", "auto"))
                norm = normalize_locale_code(pref) if pref != "auto" else "auto"
                self._preference = norm if norm in SUPPORTED_LANGUAGES else "auto"
            except (OSError, json.JSONDecodeError):
                self._preference = "auto"
        return self._preference

    def save_preference(self, preference: str) -> None:
        norm = "auto" if preference == "auto" else normalize_locale_code(preference)
        if norm not in SUPPORTED_LANGUAGES:
            norm = "auto"
        self._preference = norm
        self._override_lang = None
        path = self.settings_path
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            existing: dict[str, object] = {}
            if path.is_file():
                try:
                    existing = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    existing = {}
            existing["language"] = norm
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(path)
        except OSError:
            pass
        self._notify()

    def set_runtime_override(self, lang: str | None) -> None:
        """Override language for the current process without modifying settings.json."""
        if not lang:
            self._override_lang = None
        elif lang == "auto":
            self._override_lang = detect_system_locale()
        else:
            self._override_lang = normalize_locale_code(lang)
        self._notify()

    @property
    def preference(self) -> str:
        return self._preference

    @property
    def active_language(self) -> str:
        env_override = os.environ.get("G7KBD_UI_LANG", "").strip()
        if env_override:
            return detect_system_locale() if env_override == "auto" else normalize_locale_code(env_override)
        if self._override_lang:
            return self._override_lang
        if self._preference != "auto":
            return self._preference
        return detect_system_locale()

    def translate(self, msgid: str, **kwargs: object) -> str:
        lang = self.active_language
        catalog = _CATALOGS.get(lang, {})
        template = catalog.get(msgid, msgid)
        if kwargs:
            try:
                return template.format(**kwargs)
            except (KeyError, IndexError, ValueError):
                return msgid.format(**kwargs)
        return template

    def add_listener(self, callback: Callable[[str], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[str], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify(self) -> None:
        active = self.active_language
        for cb in list(self._listeners):
            cb(active)


_GLOBAL_I18N: I18nManager | None = None


def get_i18n() -> I18nManager:
    global _GLOBAL_I18N
    if _GLOBAL_I18N is None:
        _GLOBAL_I18N = I18nManager()
    return _GLOBAL_I18N


def tr(msgid: str, **kwargs: object) -> str:
    """Translate `msgid` using the active locale catalog and optional named placeholders."""
    return get_i18n().translate(msgid, **kwargs)
