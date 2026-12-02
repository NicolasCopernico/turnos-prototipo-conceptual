"""INV-10 (spec §17): despliegue y portabilidad, sin Docker ni red externa.

Las pruebas usan `TestClient` (sin servidor real) y lectura estática de `Dockerfile` y `.dockerignore`.
"""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main

RAIZ = Path(__file__).resolve().parent.parent
DOCKERFILE = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
DOCKERIGNORE = (RAIZ / ".dockerignore").read_text(encoding="utf-8")


def _lineas(texto: str) -> list[str]:
    """Líneas sin comentarios ni espacios sobrantes."""
    return [l.strip() for l in texto.splitlines() if l.strip() and not l.strip().startswith("#")]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "turnos_test.db")  # nunca toca turnos.db
    with TestClient(main.app) as c:
        yield c


# --------------------------------------------------------------------------
# Rutas de plataforma
# --------------------------------------------------------------------------
def test_la_raiz_sirve_la_interfaz_web(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert r.text.lstrip().lower().startswith("<!doctype html")
    assert r.text == (RAIZ / "prototipo-turnos.html").read_text(encoding="utf-8")


def test_health_responde_ok_sin_secretos_ni_servicios_externos(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("WEBHOOK_NOTIFY_URL", raising=False)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json() == {"status": "ok", "service": "turnos-agente-ia", "version": "clase8"}


# --------------------------------------------------------------------------
# Ausencia de secretos y de valores fijos
# --------------------------------------------------------------------------
def test_dockerignore_excluye_secretos_y_datos_locales():
    reglas = set(_lineas(DOCKERIGNORE))
    assert ".env" in reglas
    for requerida in (".venv/", "__pycache__/", ".git/", "tests/", "*.pyc"):
        assert requerida in reglas, f"{requerida} debe estar en .dockerignore"


def test_dockerfile_no_contiene_claves_ni_urls_privadas():
    assert "sk-ant-" not in DOCKERFILE
    assert not re.search(r"https?://", DOCKERFILE), "el Dockerfile no debe fijar URLs (p. ej. un webhook)"
    for variable in ("ANTHROPIC_API_KEY", "WEBHOOK_NOTIFY_URL"):
        assert variable not in DOCKERFILE, f"{variable} debe inyectarse en ejecución, no en la imagen"
    assert not re.search(r"^\s*COPY\b.*\.env", DOCKERFILE, re.M)


def test_dockerfile_cumple_la_base_de_inv10():
    assert re.search(r"^FROM python:3\.11-slim\s*$", DOCKERFILE, re.M)
    cmd = re.search(r"^CMD (.*)$", DOCKERFILE, re.M).group(1)
    assert "0.0.0.0" in cmd and "${PORT:-8000}" in cmd
    assert "--reload" not in cmd


def test_ningun_fuente_python_ni_el_html_contiene_claves_reales():
    for archivo in [*RAIZ.glob("*.py"), RAIZ / "prototipo-turnos.html", RAIZ / ".env_ejm"]:
        assert "sk-ant-" not in archivo.read_text(encoding="utf-8"), archivo.name
