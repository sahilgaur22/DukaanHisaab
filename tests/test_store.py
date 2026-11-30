"""Tests for JsonStore locking, empty-seed safety, and first-start seeding."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.store import DEFAULT_COLLECTIONS, JsonStore


def test_store_initializes_without_seed_dir(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    store = JsonStore(data_dir=data_dir, seed_dir=tmp_path / "missing_seed")
    store.ensure_initialized()

    assert data_dir.is_dir()
    for name in DEFAULT_COLLECTIONS:
        assert (data_dir / f"{name}.json").is_file()
        assert store.read(name) == DEFAULT_COLLECTIONS[name]


def test_store_recovers_from_empty_or_corrupt_json(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    store = JsonStore(data_dir=data_dir)
    store.ensure_initialized()

    (data_dir / "customers.json").write_text("", encoding="utf-8")
    (data_dir / "orders.json").write_text("{broken json", encoding="utf-8")

    assert store.read("customers") == []
    assert store.read("orders") == []


def test_store_seeds_once_without_overwriting(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    (seed_dir / "customers.json").write_text(
        json.dumps([{"id": "c1", "name": "Ramesh"}]), encoding="utf-8"
    )

    data_dir = tmp_path / "data"
    store = JsonStore(data_dir=data_dir, seed_dir=seed_dir)
    assert store.read("customers") == [{"id": "c1", "name": "Ramesh"}]

    store.write("customers", [{"id": "c1", "name": "Ramesh"}, {"id": "c2", "name": "Sita"}])
    store.ensure_initialized()
    assert len(store.read("customers")) == 2


def test_store_concurrent_updates_preserve_all_items(tmp_path: Path) -> None:
    store = JsonStore(data_dir=tmp_path / "data")
    store.ensure_initialized()

    def add_item(idx: int) -> None:
        store.update("ledger", lambda rows: [*rows, {"idx": idx}])

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(add_item, range(40)))

    rows = store.read("ledger")
    assert len(rows) == 40
    assert {r["idx"] for r in rows} == set(range(40))


def test_app_startup_creates_data_dir(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "app_data"
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
    assert data_dir.is_dir()
    assert (data_dir / "settings.json").is_file()
