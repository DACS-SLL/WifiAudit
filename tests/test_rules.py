from fastapi.testclient import TestClient
import pytest

from backend.app import create_app
from backend.rules import RULES_VERSION, evaluate


@pytest.mark.parametrize("protocol,cipher,level,rule", [
    ("OPEN", None, "highRisk", "R01"), ("WEP", None, "highRisk", "R02"),
    ("WPA", "TKIP", "highRisk", "R02"), ("WPA2", "CCMP/TKIP", "highRisk", "R02"),
    ("WPA2", "CCMP", "review", "R04"), ("WPA3", "CCMP", "review", "R04"),
    ("WPA2/WPA3", "CCMP", "review", "R03"),
    ("Cableada", None, "notApplicable", "N01"),
    (None, None, "unknown", "U02"), ("WPA4", "CCMP", "unknown", "U02"),
    ("WPA3", "SAE", "unknown", "U01"), ("WPA2", "AES", "unknown", "U03"),
    ("WPA2", None, "unknown", "U03"),
])
def test_security_protocol_rules(protocol, cipher, level, rule):
    item = {"securityProtocol": protocol, "cipher": cipher, "wifiStandard": "802.11ax"}
    result = evaluate(item)
    assert (result["level"], result["ruleId"], result["rulesVersion"]) == (level, rule, RULES_VERSION)
    item["wifiStandard"] = "802.11n"
    assert evaluate(item) == result


def test_old_field_does_not_drive_security():
    assert evaluate({"protocol": "WEP", "wifiStandard": "WPA3"})["level"] == "unknown"


def test_assessment_snapshot_survives_rule_change(tmp_path):
    token = "test-only-token-with-at-least-32-characters"
    headers = {"Authorization": f"Bearer {token}"}
    with TestClient(create_app(tmp_path / "db.sqlite", token), headers=headers) as client:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        item = client.post("/api/v1/networks", json={"assetId": "lab", "ssid": "Lab",
            "securityProtocol": "WEP", "source": "synthetic", "observedAt": now})
        assert item.status_code == 201
        permission = client.post("/api/v1/authorizations", json={"assetId": "lab",
            "scope": "configurationAssessment", "actorName": "Test", "confirmed": True}).json()["id"]
        record = client.post("/api/v1/audits", json={"assetId": "lab", "authorizationId": permission}).json()
        assert record["result"]["level"] == "highRisk"
    def changed(_):
        raise AssertionError("No se debe recalcular el historial")
    with TestClient(create_app(tmp_path / "db.sqlite", token, evaluator=changed), headers=headers) as client:
        assert client.get(f"/api/v1/audits/{record['id']}").json() == record
