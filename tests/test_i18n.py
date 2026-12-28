"""Every UI text key used in the code must exist in Turkish and English."""

from __future__ import annotations

import re
from pathlib import Path

from app.ui import i18n

ROOT = Path(__file__).resolve().parent.parent
KEY_CALL = re.compile(r"""\bt\(\s*["']([a-z_]+\.[a-z0-9_.]*[a-z0-9_])["']""")


def _used_keys() -> set[str]:
    keys: set[str] = set()
    for path in (ROOT / "app").rglob("*.py"):
        keys.update(KEY_CALL.findall(path.read_text(encoding="utf-8")))
    return keys


def dynamic_keys() -> set[str]:
    """Keys built with f-strings in the code (t(f"theme.{name}") and friends)."""
    from app.ui.dialogs.help_dialogs import SHORTCUTS
    from app.ui.theme import THEMES

    keys = {f"theme.{n}" for n in THEMES} | {f"language.{c}" for c in i18n.LANGUAGES}
    keys |= {f"format.{f}" for f in ("csv", "json", "markdown", "html")}
    keys |= {f"{p}.{f}" for p in ("act.export", "filter") for f in ("json", "markdown", "html")}
    keys = {k.replace("act.export.", "act.export_") for k in keys}
    keys |= {f"plot.{c}" for c in ("line", "scatter", "bar")}
    from app.core import fake_data

    keys |= {f"fake.kind.{getattr(fake_data, n)}" for n in dir(fake_data) if n.startswith("K_")}
    keys |= {f"err.{e}" for e in ("empty_name", "empty_select", "one_select", "empty_body",
                                  "body_statements")}
    for section, shortcut, description in SHORTCUTS:
        keys |= {section, description}
        if shortcut.startswith("keys."):
            keys.add(shortcut)
    return keys


def test_all_used_keys_exist():
    missing = sorted(k for k in _used_keys() | dynamic_keys() if k not in i18n.STRINGS)
    assert missing == []


def test_every_entry_has_both_languages():
    for key, (tr, en) in i18n.STRINGS.items():
        assert tr.strip() and en.strip(), key
        assert set(re.findall(r"{(\w+)}", tr)) == set(re.findall(r"{(\w+)}", en)), key


def test_translate_and_fallbacks():
    try:
        i18n.load_language("en")
        assert i18n.t("tab.browse") == "Browse Data"
        i18n.load_language("xx")
        assert i18n.current_language() == "tr"
    finally:
        i18n.load_language("tr")
    assert i18n.t("tab.browse") == "Veriyi Gözat"
    assert i18n.t("no.such.key") == "no.such.key"
    assert i18n.t("status.saved", path="a.db") == "Kaydedildi: a.db"
