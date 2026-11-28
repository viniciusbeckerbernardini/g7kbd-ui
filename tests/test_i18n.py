# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for internationalization (i18n), locale detection, catalog completeness, and live UI switching."""

from __future__ import annotations

import ast
import string
from pathlib import Path

from g7kbd_ui.core.controller import AppController
from g7kbd_ui.core.systemd_manager import UNIT_DESCRIPTIONS
from g7kbd_ui.i18n import (
    I18nManager,
    detect_system_locale,
    get_i18n,
    normalize_locale_code,
    tr,
)
from g7kbd_ui.i18n.es import CATALOG_ES
from g7kbd_ui.i18n.pt_br import CATALOG_PT_BR
from g7kbd_ui.models.constants import (
    EFFECT_DEFINITIONS,
    POWER_SLOTS,
    SAFE_RAW_TEMPLATES,
    ZONES_4,
)
from g7kbd_ui.ui.main_window import MainWindow

REPO_ROOT = Path(__file__).resolve().parents[1]


def _extract_placeholders(template: str) -> set[str]:
    formatter = string.Formatter()
    return {
        field_name
        for _, field_name, _, _ in formatter.parse(template)
        if field_name is not None
    }


def test_locale_normalization_and_system_detection(monkeypatch) -> None:
    assert normalize_locale_code("pt_BR.UTF-8") == "pt_BR"
    assert normalize_locale_code("pt-PT") == "pt_BR"
    assert normalize_locale_code("es_MX.UTF-8") == "es"
    assert normalize_locale_code("es-AR") == "es"
    assert normalize_locale_code("en_US.UTF-8") == "en"
    assert normalize_locale_code("de_DE.UTF-8") == "en"
    assert normalize_locale_code("C.UTF-8") == "en"

    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        monkeypatch.delenv(var, raising=False)

    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    assert detect_system_locale() == "pt_BR"

    monkeypatch.setenv("LC_MESSAGES", "es_ES.UTF-8")
    assert detect_system_locale() == "es"

    monkeypatch.setenv("LC_ALL", "en_GB.UTF-8")
    assert detect_system_locale() == "en"


def test_i18n_manager_settings_persistence_and_overrides(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("G7KBD_UI_LANG", raising=False)
    monkeypatch.setenv("LC_ALL", "en_US.UTF-8")

    settings_file = tmp_path / "settings.json"
    mgr = I18nManager(settings_path=settings_file)
    assert mgr.preference == "auto"
    assert mgr.active_language == "en"
    assert mgr.translate("Zones & Effects") == "Zones & Effects"

    mgr.save_preference("pt_BR")
    assert settings_file.is_file()
    assert mgr.active_language == "pt_BR"
    assert mgr.translate("Zones & Effects") == "Zonas e Efeitos"

    # Reload from disk
    mgr2 = I18nManager(settings_path=settings_file)
    assert mgr2.preference == "pt_BR"
    assert mgr2.active_language == "pt_BR"

    # Runtime CLI override (--lang es) wins without overwriting persisted preference
    mgr2.set_runtime_override("es")
    assert mgr2.active_language == "es"
    assert mgr2.translate("Zones & Effects") == "Zonas y Efectos"

    # Environment variable override
    monkeypatch.setenv("G7KBD_UI_LANG", "en")
    mgr3 = I18nManager(settings_path=settings_file)
    assert mgr3.active_language == "en"


def test_ast_catalog_completeness_and_placeholder_parity() -> None:
    """Every tr('...') literal and model/constant key in g7kbd_ui must exist in pt_BR and es."""
    pkg_dir = REPO_ROOT / "g7kbd_ui"
    required_keys: set[str] = set()

    for py_file in pkg_dir.rglob("*.py"):
        if py_file.parent.name == "i18n":
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "tr"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                required_keys.add(node.args[0].value)

    # Also include dynamic definitions stored in constants & systemd_manager
    for z in ZONES_4:
        required_keys.add(z._label_key)
        required_keys.add(z._short_key)
    for e in EFFECT_DEFINITIONS.values():
        required_keys.add(e._label_key)
        required_keys.add(e._desc_key)
    for s in POWER_SLOTS:
        required_keys.add(s._desc_key)
    for title, _hex, desc in SAFE_RAW_TEMPLATES:
        required_keys.add(title)
        required_keys.add(desc)
    for desc in UNIT_DESCRIPTIONS.values():
        required_keys.add(desc)

    missing_pt = sorted(k for k in required_keys if k not in CATALOG_PT_BR)
    missing_es = sorted(k for k in required_keys if k not in CATALOG_ES)
    assert not missing_pt, f"Missing keys in CATALOG_PT_BR: {missing_pt}"
    assert not missing_es, f"Missing keys in CATALOG_ES: {missing_es}"

    # Verify format placeholder parity across all catalog entries
    for en_key, pt_val in CATALOG_PT_BR.items():
        assert _extract_placeholders(en_key) == _extract_placeholders(pt_val), (
            f"Placeholder mismatch in pt_BR for key: {en_key!r}"
        )
    for en_key, es_val in CATALOG_ES.items():
        assert _extract_placeholders(en_key) == _extract_placeholders(es_val), (
            f"Placeholder mismatch in es for key: {en_key!r}"
        )


def test_live_main_window_language_switching(qtbot, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("G7KBD_UI_LANG", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    i18n = get_i18n()
    i18n.set_runtime_override(None)
    i18n.save_preference("en")

    ctrl = AppController(
        dev_mock_mode=True,
        presets_path=tmp_path / "presets.json",
        conf_path=tmp_path / "g7kbd.conf",
    )
    win = MainWindow(ctrl)
    qtbot.addWidget(win)

    assert "Zones & Effects" in win._nav_buttons["lighting"].text().replace("&&", "&")
    assert "Persistence & Slots" in win._nav_buttons["persistence"].text().replace("&&", "&")
    assert win.view_lighting.btn_apply_all.text() == "Apply Full Configuration (4 Zones)"

    # Switch live to Portuguese
    win.set_language("pt_BR")
    assert "Zonas e Efeitos" in win._nav_buttons["lighting"].text().replace("&&", "&")
    assert "Persistência e Slots" in win._nav_buttons["persistence"].text().replace("&&", "&")
    assert win.view_lighting.btn_apply_all.text() == "Aplicar Configuração Completa (4 Zonas)"

    # Switch live to Spanish
    win.set_language("es")
    assert "Zonas y Efectos" in win._nav_buttons["lighting"].text().replace("&&", "&")
    assert "Persistencia y Ranuras" in win._nav_buttons["persistence"].text().replace("&&", "&")
    assert win.view_lighting.btn_apply_all.text() == "Aplicar Configuración Completa (4 Zonas)"

    # Switch back to English
    win.set_language("en")
    assert "Zones & Effects" in win._nav_buttons["lighting"].text().replace("&&", "&")
    assert "Persistence & Slots" in win._nav_buttons["persistence"].text().replace("&&", "&")
    assert win.view_lighting.btn_apply_all.text() == "Apply Full Configuration (4 Zones)"
    win.close()
