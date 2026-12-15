"""Editor local de reglas de evaluación: las define el personal de TI y la evaluación las usa."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from backend.app import create_app


TOKEN = "test-only-token-with-at-least-32-characters"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
RULE_IDS = {"N01", "R01", "R02", "U01", "U02", "U03", "R03", "R04"}


def _payload(client):
    got = client.get("/api/v1/policy/rules", headers=AUTH).json()
    return got, {k: got[k] for k in ("organization", "version", "rules")}


def test_default_rules_then_local_override_used_in_audit(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        got, payload = _payload(client)
        assert got["source"] == "default" and got["editable"] is True
        assert set(got["rules"]) == RULE_IDS

        payload["rules"]["R04"]["explanation"] = "Estándar interno: WPA2/CCMP requiere revisión del equipo de TI."
        payload["rules"]["R04"]["recommendations"] = ["Aplicar la línea base de seguridad del laboratorio."]
        put = client.put("/api/v1/policy/rules", headers=AUTH, json=payload)
        assert put.status_code == 200 and put.json()["source"] == "local"
        assert client.get("/api/v1/policy/rules", headers=AUTH).json()["source"] == "local"

        client.post("/api/v1/networks", headers=AUTH, json={
            "assetId": "lab-01", "ssid": "Lab", "securityProtocol": "WPA2", "cipher": "CCMP",
            "observedAt": datetime(2026, 12, 14, tzinfo=timezone.utc).isoformat(), "source": "manual",
        }).raise_for_status()
        permission = client.post("/api/v1/authorizations", headers=AUTH, json={
            "assetId": "lab-01", "confirmed": True, "actorName": "Daniel", "scope": "configurationAssessment",
        }).json()
        audit = client.post("/api/v1/audits", headers=AUTH, json={
            "assetId": "lab-01", "authorizationId": permission["id"],
        }).json()
        assert audit["result"]["explanation"] == "Estándar interno: WPA2/CCMP requiere revisión del equipo de TI."
        assert audit["result"]["recommendations"] == ["Aplicar la línea base de seguridad del laboratorio."]


def test_rejects_incomplete_or_downgraded_rules(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        _, payload = _payload(client)
        missing = {**payload, "rules": {k: v for k, v in payload["rules"].items() if k != "N01"}}
        assert client.put("/api/v1/policy/rules", headers=AUTH, json=missing).status_code == 422

        _, payload = _payload(client)
        payload["rules"]["R01"]["level"] = "review"  # no se puede bajar una regla de riesgo alto
        assert client.put("/api/v1/policy/rules", headers=AUTH, json=payload).status_code == 422
