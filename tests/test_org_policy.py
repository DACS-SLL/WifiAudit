import json

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.org_policy import sign, template


def test_installable_mode_requires_chief_policy_and_approval(tmp_path, monkeypatch):
    api_token = "api-access-" + "a" * 40
    chief_token = "chief-approval-" + "b" * 40
    monkeypatch.setenv("WIFIAUDIT_INSTALLABLE_MODE", "1")
    monkeypatch.setenv("WIFIAUDIT_CHIEF_TOKEN", chief_token)
    with pytest.raises(RuntimeError, match="política"):
        create_app(db_path=tmp_path / "missing.db", token=api_token)

    policy = template("Laboratorio de prueba")
    policy["rules"]["R04"]["recommendations"] = ["Revisar la norma interna de acceso."]
    signed = sign(policy, chief_token)
    policy_path = tmp_path / "organization.json"
    policy_path.write_text(json.dumps(signed), encoding="utf-8")
    monkeypatch.setenv("WIFIAUDIT_ORG_POLICY_PATH", str(policy_path))
    app = create_app(db_path=tmp_path / "secure.db", token=api_token)
    with TestClient(app, headers={"Authorization": f"Bearer {api_token}"}) as client:
        assert client.get("/api/v1/policy/status").json()["chiefApprovalRequired"] is True
        assert client.get("/api/v1/policy/status", headers={"Authorization": "Bearer wrong"}).status_code == 401
        network = client.post("/api/v1/networks", json={
            "assetId": "lab-01", "ssid": "Red de prueba", "securityProtocol": "WPA2",
            "cipher": "CCMP", "source": "synthetic", "observedAt": "2026-12-03T00:00:00Z",
        })
        assert network.status_code == 201
        body = {"assetId": "lab-01", "actorName": "Jefe", "confirmed": True,
                "scope": "configurationAssessment", "validForMinutes": 60}
        assert client.post("/api/v1/authorizations", json=body).status_code == 403
        assert client.post("/api/v1/authorizations", json=body,
                           headers={"X-WiFiAudit-Chief-Token": "wrong"}).status_code == 403
        granted = client.post("/api/v1/authorizations", json=body,
                              headers={"X-WiFiAudit-Chief-Token": chief_token})
        assert granted.status_code == 201
        audit = client.post("/api/v1/audits", json={
            "assetId": "lab-01", "authorizationId": granted.json()["id"],
            "operation": "configurationAssessment",
        })
        assert audit.status_code == 201
        assert audit.json()["result"]["recommendations"] == ["Revisar la norma interna de acceso."]
        assert audit.json()["result"]["rulesVersion"] == "org-1.0.0"

    signed["policy"]["rules"]["R04"]["recommendations"] = ["Cambio no firmado"]
    policy_path.write_text(json.dumps(signed), encoding="utf-8")
    with pytest.raises(RuntimeError, match="firma"):
        create_app(db_path=tmp_path / "tampered.db", token=api_token)


def test_policy_cannot_weaken_high_risk_rule():
    policy = template("Laboratorio")
    policy["rules"]["R01"]["level"] = "review"
    with pytest.raises(ValueError, match="no puede reducir"):
        sign(policy, "c" * 40)


def test_policy_requires_recommendations_and_limitations():
    policy = template("Laboratorio")
    policy["rules"]["R04"]["limitations"] = []
    with pytest.raises(ValueError, match="limitations"):
        sign(policy, "c" * 40)
