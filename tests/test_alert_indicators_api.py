"""Catálogo local de indicadores de alerta: el personal de TI lo ancla a su estándar."""

from fastapi.testclient import TestClient

from backend.app import create_app


TOKEN = "test-only-token-with-at-least-32-characters"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
IDS = {"unknownRadioForAuthorizedSsid", "securityDowngrade", "securityMismatch",
       "cipherMismatch", "unexpectedChannel", "abruptSignalChange"}


def test_default_then_local_override(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        got = client.get("/api/v1/policy/alert-indicators", headers=AUTH).json()
        assert got["source"] == "default" and got["editable"] is True
        assert set(got["indicators"]) == IDS

        payload = {k: got[k] for k in ("version", "indicators")}
        payload["indicators"]["securityDowngrade"]["recommendation"] = "Aplicar el estándar interno de inmediato."
        put = client.put("/api/v1/policy/alert-indicators", headers=AUTH, json=payload)
        assert put.status_code == 200 and put.json()["source"] == "local"

        again = client.get("/api/v1/policy/alert-indicators", headers=AUTH).json()
        assert again["source"] == "local"
        assert again["indicators"]["securityDowngrade"]["recommendation"] == "Aplicar el estándar interno de inmediato."


def test_rejects_incomplete_catalog(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        got = client.get("/api/v1/policy/alert-indicators", headers=AUTH).json()
        payload = {k: got[k] for k in ("version", "indicators")}
        del payload["indicators"]["cipherMismatch"]
        assert client.put("/api/v1/policy/alert-indicators", headers=AUTH, json=payload).status_code == 422
