from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from backend.app import create_app
from backend.rules import evaluate, RULES_VERSION


@pytest.mark.parametrize("protocol,cipher,level,rule", [
    ("Abierta", None, "highRisk", "R01"),
    ("OPEN", "NONE", "highRisk", "R01"),
    ("WEP", None, "highRisk", "R02"),
    ("WPA", "TKIP", "highRisk", "R02"),
    ("WPA/WPA2", "CCMP", "highRisk", "R02"),
    ("WPA2", "CCMP/TKIP", "highRisk", "R02"),
    (None, "TKIP", "highRisk", "R02"),
    ("WPA2", "CCMP", "review", "R04"),
    ("WPA3", "CCMP", "review", "R04"),
    ("WPA3", "GCMP-256", "review", "R04"),
    ("WPA2/WPA3", "CCMP", "review", "R03"),
    ("Cableada", None, "notApplicable", "N01"),
    (None, None, "unknown", "U02"),
    ("Desconocido", "CCMP", "unknown", "U02"),
    ("WPA4", "CCMP", "unknown", "U02"),
    ("WPA3", "SAE", "unknown", "U01"),
    ("WPA2", "AES", "unknown", "U03"),
    ("WPA2", None, "unknown", "U03"),
    ("WPA3", "Desconocido", "unknown", "U03"),
    ("WPA3", "NOT-CCMP", "unknown", "U03"),
    (" wpa2 ", " ccmp ", "review", "R04"),
])
def test_rules(protocol, cipher, level, rule):
    observation = {"protocol": protocol, "cipher": cipher}
    result = evaluate(observation)
    assert result["level"] == level
    assert result["ruleId"] == rule
    assert result["rulesVersion"] == RULES_VERSION
    assert result["explanation"] and result["recommendations"] and result["limitations"]
    assert result == evaluate(observation)
    assert observation == {"protocol": protocol, "cipher": cipher}


def test_real_evaluation_persisted_and_not_recomputed(tmp_path):
    path = tmp_path / "integration.db"
    token = "synthetic-test-token-at-least-32-characters"
    headers = {"Authorization": f"Bearer {token}"}
    with TestClient(create_app(path, token), headers=headers) as client:
        network = client.post("/api/v1/networks", json={
            "name": "Laboratorio sintético", "protocol": "WEP", "source": "synthetic",
        }).json()
        authorization = client.post(f"/api/v1/networks/{network['id']}/authorizations", json={
            "confirmed": True, "actorName": "Operador de prueba",
        }).json()
        response = client.post("/api/v1/audits", json={
            "networkId": network["id"], "authorizationId": authorization["id"],
        })
        assert response.status_code == 201
        audit = response.json()
        assert audit["result"]["level"] == "highRisk"
        assert audit["result"]["rulesVersion"] == RULES_VERSION
        assert datetime.fromisoformat(audit["finishedAt"]) >= datetime.fromisoformat(audit["startedAt"])
        rejected = client.post("/api/v1/audits", json={
            "networkId": network["id"], "authorizationId": authorization["id"], "operation": "capture",
        })
        assert rejected.status_code == 422
        assert len(client.get("/api/v1/audits").json()["items"]) == 1

    def changed_rules(network):
        raise AssertionError("Consultar un resultado histórico no debe recalcularlo")

    with TestClient(create_app(path, token, evaluator=changed_rules), headers=headers) as restarted:
        assert restarted.get(f"/api/v1/audits/{audit['id']}").json() == audit


def test_multiple_evaluations_keep_distinct_history(tmp_path):
    token = "synthetic-test-token-at-least-32-characters"
    with TestClient(create_app(tmp_path / "test.db", token),
                    headers={"Authorization": f"Bearer {token}"}) as client:
        network = client.post("/api/v1/networks", json={"name": "A", "source": "synthetic"}).json()
        auth = client.post(f"/api/v1/networks/{network['id']}/authorizations", json={
            "confirmed": True, "actorName": "Operador",
        }).json()
        body = {"networkId": network["id"], "authorizationId": auth["id"]}
        first = client.post("/api/v1/audits", json=body).json()
        second = client.post("/api/v1/audits", json=body).json()
        assert first["id"] != second["id"]
        assert first["result"]["level"] == "unknown"
        assert len(client.get("/api/v1/audits").json()["items"]) == 2
