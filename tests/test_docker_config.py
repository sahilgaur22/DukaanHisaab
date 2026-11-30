"""Validation tests for Dockerfile and docker-compose.yml configuration."""

from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent


def test_dockerfile_basics() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "python:3.11-slim" in dockerfile
    assert "ffmpeg" in dockerfile
    assert "EXPOSE 3000" in dockerfile
    assert "uvicorn app.main:app" in dockerfile


def test_compose_configuration() -> None:
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    assert "app" in services
    assert "ollama" in services
    assert "3000:3000" in services["app"]["ports"]
    assert "dukaan_data:/app/data" in services["app"]["volumes"]
    assert "depends_on" not in services["app"]
    assert "dukaan_data" in compose["volumes"]
    assert "ollama_models" in compose["volumes"]
