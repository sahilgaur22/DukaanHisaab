"""Tests for Render deployment config, PORT handling, and HF Spaces compatibility."""

from pathlib import Path
import yaml
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

ROOT = Path(__file__).resolve().parent.parent


def test_render_yaml_free_docker_config() -> None:
    config = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))
    services = config["services"]
    assert len(services) == 1
    svc = services[0]
    assert svc["type"] == "web"
    assert svc["runtime"] == "docker"
    assert svc["plan"] == "free"
    assert svc["healthCheckPath"] == "/health"

    env_map = {item["key"]: item for item in svc["envVars"]}
    assert env_map["GROQ_API_KEY"].get("sync") is False
    assert env_map["GEMINI_API_KEY"].get("sync") is False
    assert env_map["AUTO_SEND_ENABLED"]["value"] == "false"


def test_port_env_handling_local_and_spaces(monkeypatch) -> None:
    monkeypatch.delenv("PORT", raising=False)
    assert get_settings().port == 3000

    monkeypatch.setenv("PORT", "7860")
    assert get_settings().port == 7860

    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["port"] == 7860


def test_dockerfile_hf_spaces_compatibility() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "${PORT:-3000}" in dockerfile
    assert "chmod 777 /app/data" in dockerfile
