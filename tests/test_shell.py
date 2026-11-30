"""Tests for app shell, icons, bilingual i18n copy, settings API, and offline assets."""

from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"


def test_generated_icons_and_logo_present() -> None:
    assert (WEB_DIR / "assets" / "logo.svg").is_file()
    icons_dir = WEB_DIR / "assets" / "icons"
    for name in ("favicon.ico", "favicon-32.png", "apple-touch-icon.png", "icon-192.png", "icon-512.png"):
        path = icons_dir / name
        assert path.is_file(), f"Missing generated icon: {name}"
        assert path.stat().st_size > 100


def test_shell_and_settings_endpoints(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        r_index = client.get("/")
        assert r_index.status_code == 200
        assert "/static/js/app.js" in r_index.text
        assert "/static/css/app.css" in r_index.text
        assert "/manifest.webmanifest" in r_index.text

        assert client.get("/favicon.ico").status_code == 200
        manifest = client.get("/manifest.webmanifest")
        assert manifest.status_code == 200
        assert manifest.json()["theme_color"] == "#7E6A52"

        s1 = client.get("/api/settings")
        assert s1.status_code == 200
        s2 = client.patch("/api/settings", json={"shop_name": "Gupta Kirana", "language": "hi", "always_speak": True})
        assert s2.status_code == 200
        assert s2.json()["shop_name"] == "Gupta Kirana"
        assert s2.json()["language"] == "hi"
        assert s2.json()["always_speak"] is True


def test_i18n_fixed_strings_and_single_language_separation() -> None:
    i18n_js = (WEB_DIR / "js" / "i18n.js").read_text(encoding="utf-8")
    assert 'en: "To Collect", hi: "कुल बकाया"' in i18n_js
    assert 'en: "Got Payment", hi: "पैसे मिले"' in i18n_js
    assert 'en: "Remind", hi: "रिमाइंडर भेजें"' in i18n_js
    assert 'en: "Needs Review", hi: "जाँच बाकी"' in i18n_js
    assert 'en: "Save", hi: "सेव करें"' in i18n_js
    assert "Intl.NumberFormat(\"en-IN\"" in i18n_js

    # Verify zero external CDN URLs or pure black #000000 in all web assets
    for path in list(WEB_DIR.rglob("*.css")) + list(WEB_DIR.rglob("*.js")) + list(WEB_DIR.rglob("*.html")):
        txt = path.read_text(encoding="utf-8")
        assert "#000000" not in txt.lower(), f"Pure black found in {path}"
        assert "http://" not in txt.lower() and "https://" not in txt.lower(), f"External URL in {path}"
