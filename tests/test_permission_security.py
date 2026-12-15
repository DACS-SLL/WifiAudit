"""Refuerzo del permiso local: motivo registrado, registro consultable y token del jefe por alcance."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from backend.app import create_app


TOKEN = "test-only-token-with-at-least-32-characters"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
CHIEF = "clave-jefe-super-secreta"


def _observe(client, asset="lab-01"):
    client.post("/api/v1/networks", headers=AUTH, json={
        "assetId": asset, "ssid": "Lab", "securityProtocol": "WPA2", "cipher": "CCMP",
        "observedAt": datetime(2026, 12, 14, tzinfo=timezone.utc).isoformat(), "source": "manual",
    }).raise_for_status()


def _grant(client, scope, headers=AUTH, reason="Motivo de prueba."):
    return client.post("/api/v1/authorizations", headers=headers, json={
        "assetId": "lab-01", "confirmed": True, "actorName": "Daniel", "scope": scope, "reason": reason,
    })


def test_reason_is_stored_and_listed(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        _observe(client)
        created = _grant(client, "configurationAssessment", reason="Auditoría trimestral del laboratorio.")
        assert created.status_code == 201 and created.json()["reason"] == "Auditoría trimestral del laboratorio."
        listed = client.get("/api/v1/authorizations?assetId=lab-01", headers=AUTH).json()
        assert listed["items"][0]["reason"] == "Auditoría trimestral del laboratorio."
        assert listed["items"][0]["actorName"] == "Daniel"


def test_chief_token_gates_sensitive_scopes(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        _observe(client)
        assert _grant(client, "controlledCredentialTest").status_code == 201  # sin token configurado: permitido

        assert client.put("/api/v1/policy/chief-token", headers=AUTH, json={"token": CHIEF}).json()["configured"] is True
        assert client.get("/api/v1/policy/status", headers=AUTH).json()["chiefTokenConfigured"] is True

        assert _grant(client, "controlledCredentialTest").status_code == 403  # ahora exige el token
        assert _grant(client, "controlledCredentialTest",
                      headers={**AUTH, "X-WiFiAudit-Chief-Token": CHIEF}).status_code == 201
        assert _grant(client, "configurationAssessment").status_code == 201  # alcance no sensible sigue libre


def test_changing_chief_token_requires_the_current_one(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        client.put("/api/v1/policy/chief-token", headers=AUTH, json={"token": CHIEF}).raise_for_status()
        assert client.put("/api/v1/policy/chief-token", headers=AUTH,
                          json={"token": "otra-clave-larga-123"}).status_code == 403
        assert client.put("/api/v1/policy/chief-token", headers=AUTH,
                          json={"token": "otra-clave-larga-123", "currentToken": CHIEF}).status_code == 200
