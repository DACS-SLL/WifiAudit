from datetime import datetime, timedelta, timezone
import sqlite3

from fastapi.testclient import TestClient
import pytest

from backend.app import create_app


TOKEN = "test-only-token-with-at-least-32-characters"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def stub_evaluation(network):
    return {"level": "unknown", "explanation": "Evaluador aislado de prueba.",
            "ruleId": "TEST", "rulesVersion": "test", "recommendations": [], "limitations": []}


@pytest.fixture
def setup(tmp_path):
    path = tmp_path / "test.db"
    time = [datetime(2026, 11, 16, 15, tzinfo=timezone.utc)]
    calls = []

    def evaluator(network):
        calls.append(network)
        return stub_evaluation(network)

    app = create_app(path, TOKEN, clock=lambda: time[0], evaluator=evaluator)
    with TestClient(app, headers=HEADERS) as client:
        yield client, path, time, calls


def network(client, name="Laboratorio sintético"):
    response = client.post("/api/v1/networks", json={
        "name": name, "protocol": "WPA2", "cipher": "CCMP", "source": "synthetic",
        "channel": 6, "signalDbm": -58,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def permission(client, identity):
    response = client.post(f"/api/v1/networks/{identity}/authorizations", json={
        "confirmed": True, "actorName": "Operador de prueba", "validForMinutes": 60,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def audit(client, identity, authorization):
    return client.post("/api/v1/audits", json={
        "networkId": identity, "authorizationId": authorization,
    })


def test_persistence_after_restart(setup):
    client, path, time, _ = setup
    identity = network(client)
    auth = permission(client, identity)
    response = audit(client, identity, auth)
    assert response.status_code == 201
    record = response.json()
    with TestClient(create_app(path, TOKEN, clock=lambda: time[0], evaluator=stub_evaluation), headers=HEADERS) as restarted:
        assert restarted.get(f"/api/v1/audits/{record['id']}").json() == record
        assert restarted.get(f"/api/v1/networks/{identity}").status_code == 200
        assert restarted.get("/api/v1/audits").json()["items"] == [record]
        assert audit(restarted, identity, auth).status_code == 201
    assert record["durationMs"] >= 0
    assert record["networkSnapshot"]["source"] == "synthetic"


@pytest.mark.parametrize("mode", ["missing", "otherNetwork", "expired", "revoked"])
def test_permission_failure_never_evaluates_or_persists(setup, mode):
    client, _, time, calls = setup
    identity = network(client)
    auth = permission(client, network(client, "Otro laboratorio") if mode == "otherNetwork" else identity)
    if mode == "missing":
        auth = "missing"
    elif mode == "expired":
        time[0] += timedelta(minutes=60)
    elif mode == "revoked":
        first = client.post(f"/api/v1/authorizations/{auth}/revoke").json()
        assert client.post(f"/api/v1/authorizations/{auth}/revoke").json() == first
    response = audit(client, identity, auth)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "authorization_invalid"
    assert calls == []
    assert client.get("/api/v1/audits").json()["items"] == []


def test_storage_failure_returns_safe_error_and_no_partial_audit(setup):
    client, path, _, _ = setup
    identity = network(client)
    auth = permission(client, identity)
    with sqlite3.connect(path) as connection:
        connection.execute("""CREATE TRIGGER simulate_storage_failure BEFORE INSERT ON audits
            BEGIN SELECT RAISE(ABORT, 'internal-storage-detail'); END""")
    response = audit(client, identity, auth)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "storage_unavailable"
    assert "internal-storage-detail" not in response.text
    assert client.get("/api/v1/audits").json()["items"] == []


@pytest.mark.parametrize("confirmed", [False, "true", 1, None])
def test_consent_must_be_explicit_boolean(setup, confirmed):
    client, _, _, _ = setup
    identity = network(client)
    response = client.post(f"/api/v1/networks/{identity}/authorizations", json={
        "confirmed": confirmed, "actorName": "Operador",
    })
    assert response.status_code == 422


def test_authentication_required_on_every_api_operation(setup):
    client, path, _, _ = setup
    with TestClient(create_app(path, TOKEN)) as anonymous:
        for method, url, body in [
            ("GET", "/api/v1/networks", None), ("GET", "/api/v1/networks/missing", None),
            ("GET", "/api/v1/audits", None), ("GET", "/api/v1/audits/missing", None),
            ("POST", "/api/v1/networks", {"name": "A", "source": "synthetic"}),
            ("POST", "/api/v1/networks/missing/authorizations", {"confirmed": True, "actorName": "A"}),
            ("POST", "/api/v1/authorizations/missing/revoke", None),
            ("POST", "/api/v1/audits", {"networkId": "A", "authorizationId": "B"}),
        ]:
            assert anonymous.request(method, url, json=body).status_code == 401
        assert anonymous.get("/api/v1/networks", headers={"Authorization": "Bearer incorrect"}).status_code == 401
        assert anonymous.get("/health").status_code == 200


@pytest.mark.parametrize("patch", [
    {"authorized": True}, {"signalDbm": "-58 dBm"}, {"channel": 0}, {"channel": True},
    {"source": "realCapture"}, {"name": "  "}, {"password": "never-echo-this-secret"},
])
def test_invalid_network_rejected_without_echoing_input(setup, patch):
    client, _, _, _ = setup
    response = client.post("/api/v1/networks", json={"name": "A", "source": "synthetic", **patch})
    assert response.status_code == 422
    assert "never-echo-this-secret" not in response.text
    assert client.get("/api/v1/networks").json()["items"] == []


def test_empty_pagination_and_missing_records(setup):
    client, _, _, _ = setup
    assert client.get("/api/v1/networks").json()["items"] == []
    assert client.get("/api/v1/networks/missing").status_code == 404
    assert client.get("/api/v1/audits/missing").status_code == 404
    assert client.get("/api/v1/networks?limit=101").status_code == 422
    first = network(client)
    second = network(client)
    all_items = client.get("/api/v1/networks").json()["items"]
    assert len(all_items) == 2
    assert client.get("/api/v1/networks?limit=1&offset=1").json()["items"] == all_items[1:]
    auth = permission(client, first)
    assert audit(client, first, auth).status_code == 201
    assert client.get(f"/api/v1/audits?networkId={second}").json()["items"] == []


def test_unknown_database_version_is_not_modified(tmp_path):
    path = tmp_path / "future.db"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 999")
    with pytest.raises(RuntimeError, match="migración"):
        create_app(path, TOKEN)


def test_short_token_fails_before_creating_database(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(RuntimeError, match="WIFIAUDIT_API_TOKEN"):
        create_app(path, "short")
    assert not path.exists()


def test_evaluation_failure_rolls_back(setup):
    client, path, time, _ = setup
    identity = network(client)
    auth = permission(client, identity)

    def broken(network):
        raise RuntimeError("Evaluator failed")

    with TestClient(create_app(path, TOKEN, clock=lambda: time[0], evaluator=broken), headers=HEADERS,
                    raise_server_exceptions=False) as failed:
        assert audit(failed, identity, auth).status_code == 500
    assert client.get("/api/v1/audits").json()["items"] == []
