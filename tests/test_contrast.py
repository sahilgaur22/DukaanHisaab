"""WCAG 2.1 contrast and offline design-token verification tests."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
TOKENS_PATH = WEB_DIR / "css" / "tokens.css"
PREVIEW_PATH = WEB_DIR / "preview.html"


def _parse_hex_tokens(css_text: str) -> dict[str, str]:
    return {
        f"--{name}": f"#{hex_val.upper()}"
        for name, hex_val in re.findall(r"--([a-z0-9-]+)\s*:\s*#([0-9a-fA-F]{6})\b", css_text)
    }


def _relative_luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i : i + 2], 16) / 255.0 for i in (1, 3, 5))

    def _chan(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * _chan(r) + 0.7152 * _chan(g) + 0.0722 * _chan(b)


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = sorted([_relative_luminance(fg), _relative_luminance(bg)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def test_wcag_contrast_for_all_used_token_pairs() -> None:
    css = TOKENS_PATH.read_text(encoding="utf-8")
    tokens = _parse_hex_tokens(css)

    # Normal text & meaningful icon/label pairs (>= 4.5:1)
    text_pairs = [
        ("--text", "--canvas"),
        ("--text", "--card"),
        ("--text-2", "--card"),
        ("--text-2", "--canvas"),
        ("--on-primary", "--primary"),
        ("--on-primary", "--primary-press"),
        ("--text", "--divider"),
        ("--text", "--accent-soft"),
        ("--ok-tx", "--ok-bg"),
        ("--pend-tx", "--pend-bg"),
        ("--over-tx", "--over-bg"),
        ("--info-tx", "--info-bg"),
    ]
    for fg_tok, bg_tok in text_pairs:
        ratio = contrast_ratio(tokens[fg_tok], tokens[bg_tok])
        assert ratio >= 4.5, f"{fg_tok} on {bg_tok} failed 4.5:1 ({ratio:.2f}:1)"

    # Control boundary pairs (>= 3.0:1)
    control_pairs = [
        ("--control-border", "--card"),
        ("--control-border", "--canvas"),
        ("--primary", "--card"),
        ("--primary", "--canvas"),
    ]
    for fg_tok, bg_tok in control_pairs:
        ratio = contrast_ratio(tokens[fg_tok], tokens[bg_tok])
        assert ratio >= 3.0, f"{fg_tok} on {bg_tok} failed 3.0:1 ({ratio:.2f}:1)"

    # Confirm decorative/divider tokens stay fill-only (not 3:1 on white)
    assert contrast_ratio(tokens["--divider"], tokens["--card"]) < 3.0
    assert contrast_ratio(tokens["--accent-soft"], tokens["--card"]) < 3.0


def test_no_pure_black_or_external_cdn_links() -> None:
    css = TOKENS_PATH.read_text(encoding="utf-8")
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    for text in (css, preview):
        assert "#000000" not in text.lower()
        assert "http://" not in text.lower()
        assert "https://" not in text.lower()

    fonts_dir = WEB_DIR / "assets" / "fonts"
    assert len(list(fonts_dir.glob("*.woff2"))) == 8
    assert len(list(fonts_dir.glob("LICENSE*.txt"))) == 3


def test_style_preview_and_self_hosted_fonts_served(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        r_prev = client.get("/preview")
        assert r_prev.status_code == 200
        assert "DukaanHisaab" in r_prev.text
        assert "/static/css/tokens.css" in r_prev.text

        r_css = client.get("/static/css/tokens.css")
        assert r_css.status_code == 200
        assert "--canvas: #F9F5ED;" in r_css.text

        r_font = client.get("/static/assets/fonts/noto-sans-devanagari-400.woff2")
        assert r_font.status_code == 200
