"""Tests for customers, ledger, packing list, and agent trace UI views."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def test_customers_packing_and_trace_views_served(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        for asset in (
            "/static/js/views/customers.js",
            "/static/js/views/packing.js",
            "/static/js/views/trace.js",
        ):
            assert client.get(asset).status_code == 200


def test_views_use_tabular_nums_and_no_external_urls() -> None:
    for name in ("customers.js", "packing.js", "trace.js"):
        txt = (WEB_DIR / "js" / "views" / name).read_text(encoding="utf-8")
        assert "tabular-nums" in txt
        assert "#000000" not in txt.lower()
        assert "http://" not in txt.lower() and "https://" not in txt.lower()

    trace_js = (WEB_DIR / "js" / "views" / "trace.js").read_text(encoding="utf-8")
    assert "aria-expanded=" in trace_js
    assert "trace-timeline" in trace_js
