from datetime import datetime, timedelta, timezone
import sqlite3

from fastapi.testclient import TestClient
import pytest

from backend.app import create_app


TOKEN = "test-only-token-with-at-least-32-characters"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
START = datetime(2026, 11, 19, 15, tzinfo=timezone.utc)


@pytest.fixture
def service(tmp_path):
    path = tmp_path / "test.db"
    time = [START]
    with TestClient(create_app(path, TOKEN, clock=lambda: time[0]), headers=HEADERS) as client:
        yield client, path, time


def observation(client, asset="lab-radio-01", **changes):
    body = {"assetId": asset, "ssid": "Laboratorio sintético", "wifiStandard": "802.11ax",
            "securityProtocol": "WPA2", "cipher": "CCMP", "source": "synthetic",
            "signalPercent": 74, "signalDbm": None, "observedAt": START.isoformat(), **changes}
    return client.post("/api/v1/networks", json=body)


def permit(client, asset="lab-radio-01", scope="configurationAssessment"):
    response = client.post("/api/v1/authorizations", json={
        "assetId": asset, "confirmed": True, "actorName": "Operador de prueba",
        "scope": scope, "validForMinutes": 60,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_passive_permission_preflight_uses_backend_revocation(service):
    client, _, _ = service
    permission = permit(client, scope="passiveDiscovery")
    route = f"/api/v1/authorizations/{permission}/validity"
    query = {"assetId": "lab-radio-01", "scope": "passiveDiscovery"}
    assert client.get(route, params=query).status_code == 200
    assert client.get(route, params={**query, "assetId": "another-radio"}).status_code == 403
    assert client.post(f"/api/v1/authorizations/{permission}/revoke").status_code == 200
    assert client.get(route, params=query).status_code == 403


def audit(client, asset, permission):
    return client.post("/api/v1/audits", json={"assetId": asset, "authorizationId": permission})


def test_repeated_asset_keeps_history_and_snapshot(service):
    client, path, time = service
    first = observation(client).json()
    assert first["assetId"] == "lab-radio-01" and "id" not in first
    permission = permit(client)
    first_audit = audit(client, "lab-radio-01", permission).json()
    time[0] += timedelta(minutes=10)
    second = observation(client, signalPercent=55, signalDbm=-65,
                         observedAt=(time[0] - timedelta(minutes=1)).isoformat(), wifiStandard="802.11ac").json()
    assert second["signalPercent"] == 55 and second["signalDbm"] == -65
    assert second["createdAt"] != second["observedAt"]
    second_audit = audit(client, "lab-radio-01", permission).json()
    assert first_audit["id"] != second_audit["id"]
    assert first_audit["networkSnapshot"]["signalPercent"] == 74
    assert second_audit["networkSnapshot"]["signalPercent"] == 55
    assert client.get("/api/v1/networks").json()["items"] == [second]
    assert len(client.get("/api/v1/networks/lab-radio-01/observations").json()["items"]) == 2
    with sqlite3.connect(path) as connection:
        ids = [row[0] for row in connection.execute("SELECT id FROM observations")]
        assert len(ids) == len(set(ids)) == 2
    with TestClient(create_app(path, TOKEN, clock=lambda: time[0]), headers=HEADERS) as restarted:
        assert restarted.get(f"/api/v1/audits/{first_audit['id']}").json() == first_audit


@pytest.mark.parametrize("case", ["missing", "otherAsset", "wrongScope", "expired", "revoked"])
def test_invalid_assessment_permission_creates_no_audit(service, case):
    client, _, time = service
    observation(client)
    if case == "otherAsset":
        observation(client, asset="other-radio")
    auth = permit(client, "other-radio" if case == "otherAsset" else "lab-radio-01",
                  "passiveDiscovery" if case == "wrongScope" else "configurationAssessment")
    if case == "missing":
        auth = "missing"
    elif case == "expired":
        time[0] += timedelta(minutes=60)
    elif case == "revoked":
        assert client.post(f"/api/v1/authorizations/{auth}/revoke").status_code == 200
    response = audit(client, "lab-radio-01", auth)
    assert response.status_code == 403
    assert client.get("/api/v1/audits").json()["items"] == []


@pytest.mark.parametrize("case", ["missing", "otherAsset", "wrongScope", "expired", "revoked"])
def test_detected_observation_requires_passive_permission(service, case):
    client, _, time = service
    if case == "wrongScope":
        assert observation(client).status_code == 201
    before = client.get("/api/v1/networks").json()["items"]
    auth = permit(client, "other-radio" if case == "otherAsset" else "lab-radio-01",
                  "configurationAssessment" if case == "wrongScope" else "passiveDiscovery")
    if case == "missing":
        auth = "missing"
    elif case == "expired":
        time[0] += timedelta(minutes=60)
    elif case == "revoked":
        client.post(f"/api/v1/authorizations/{auth}/revoke")
    response = observation(client, source="detected", passiveAuthorizationId=auth,
                           observedAt=time[0].isoformat())
    assert response.status_code == 403
    assert client.get("/api/v1/networks").json()["items"] == before


def test_valid_passive_permission_and_separate_assessment(service):
    client, _, _ = service
    passive = permit(client, scope="passiveDiscovery")
    response = observation(client, source="detected", passiveAuthorizationId=passive)
    assert response.status_code == 201
    assert audit(client, "lab-radio-01", passive).status_code == 403
    assess = permit(client)
    assert audit(client, "lab-radio-01", assess).status_code == 201


def test_suspicious_alert_reaches_application_only_with_live_passive_permission(service):
    client, _, time = service
    assert observation(client).status_code == 201
    passive = permit(client, scope="passiveDiscovery")
    body = {
        "assetId": "lab-radio-01",
        "passiveAuthorizationId": passive,
        "observedAt": time[0].isoformat(),
        "level": "suspicious",
        "score": 75,
        "radioRef": "radio-0123456789ab",
        "indicators": ["unknownRadioForAuthorizedSsid", "securityDowngrade"],
        "explanation": "Indicios sintéticos para revisión.",
        "limitations": ["El SSID compartido no demuestra suplantación."],
    }
    created = client.post("/api/v1/alerts", json=body)
    assert created.status_code == 201, created.text
    assert "passiveAuthorizationId" not in created.json()
    assert client.get("/api/v1/alerts").json()["items"] == [created.json()]
    assert client.post(f"/api/v1/authorizations/{passive}/revoke").status_code == 200
    assert client.post("/api/v1/alerts", json={**body, "radioRef": "radio-abcdef012345"}).status_code == 403
    assert len(client.get("/api/v1/alerts").json()["items"]) == 1


def test_timestamp_unit_and_identity_validation(service):
    client, _, time = service
    cases = [
        {"observedAt": "2026-11-19T15:00:00"},
        {"observedAt": (time[0] + timedelta(minutes=6)).isoformat()},
        {"signalPercent": 101}, {"signalDbm": "-60 dBm"},
        {"assetId": "bad asset"}, {"securityProtocol": "X" * 41},
        {"source": "realCapture"}, {"password": "never-echo-secret"},
        {"name": "legacy"}, {"protocol": "WPA2"},
    ]
    for change in cases:
        response = observation(client, **change)
        assert response.status_code == 422, response.text
        assert "never-echo-secret" not in response.text
    assert client.get("/api/v1/networks").json()["items"] == []


def test_detected_old_measurement_and_asset_conflict(service):
    client, _, time = service
    passive = permit(client, scope="passiveDiscovery")
    assert observation(client, source="detected", passiveAuthorizationId=passive,
                       observedAt=(time[0] - timedelta(hours=25)).isoformat()).status_code == 422
    assert observation(client).status_code == 201
    assert observation(client, ssid="Otro nombre").status_code == 409
    assert len(client.get("/api/v1/networks/lab-radio-01/observations").json()["items"]) == 1


def test_access_pagination_and_empty_states(service):
    client, path, _ = service
    with TestClient(create_app(path, TOKEN)) as anonymous:
        for url in ("/api/v1/networks", "/api/v1/audits", "/api/v1/networks/x"):
            assert anonymous.get(url).status_code == 401
        assert anonymous.post("/api/v1/authorizations", json={}).status_code == 401
    assert client.get("/api/v1/networks").json()["items"] == []
    assert client.get("/api/v1/networks/nope").status_code == 404
    observation(client, asset="a")
    observation(client, asset="b")
    assert len(client.get("/api/v1/networks?limit=1&offset=1").json()["items"]) == 1
    assert client.get("/api/v1/networks?limit=101").status_code == 422


def test_consent_and_storage_failure(service):
    client, path, _ = service
    observation(client)
    for confirmed in (False, "true", 1, None):
        assert client.post("/api/v1/authorizations", json={"assetId": "lab-radio-01",
            "scope": "configurationAssessment", "actorName": "A", "confirmed": confirmed}).status_code == 422
    auth = permit(client)
    with sqlite3.connect(path) as connection:
        connection.execute("""CREATE TRIGGER block_audit BEFORE INSERT ON audits
            BEGIN SELECT RAISE(ABORT, 'private-storage-error'); END""")
    response = audit(client, "lab-radio-01", auth)
    assert response.status_code == 503 and "private-storage-error" not in response.text
    assert client.get("/api/v1/audits").json()["items"] == []


def test_database_version_and_token(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 1")
    with pytest.raises(RuntimeError, match="migra"):
        create_app(path, TOKEN)
    with pytest.raises(RuntimeError, match="WIFIAUDIT_API_TOKEN"):
        create_app(tmp_path / "missing.db", "short")


def test_ep5_alert_levels_and_asset_filter(service):
    client, _, time = service
    assert client.get('/api/v1/alerts').json()['items'] == []
    for index, level in enumerate(('review', 'suspicious'), start=1):
        asset = f'lab-radio-0{index}'
        assert observation(client, asset=asset).status_code == 201
        permission = permit(client, asset=asset, scope='passiveDiscovery')
        response = client.post('/api/v1/alerts', json={
            'assetId': asset, 'passiveAuthorizationId': permission,
            'observedAt': time[0].isoformat(), 'level': level,
            'score': 40 if level == 'review' else 75,
            'radioRef': f'radio-{index:012x}',
            'indicators': ['unknownRadioForAuthorizedSsid'], 'explanation': 'Indicio para revisión humana.',
            'limitations': ['No confirma suplantación.'],
        })
        assert response.status_code == 201, response.text
    result = client.get('/api/v1/alerts').json()['items']
    assert {item['level'] for item in result} == {'review', 'suspicious'}
    filtered = client.get('/api/v1/alerts', params={'assetId': 'lab-radio-01'}).json()['items']
    assert len(filtered) == 1 and filtered[0]['level'] == 'review'
    assert observation(client, asset='lab-radio-03').status_code == 201
    assert client.get('/api/v1/alerts', params={'assetId': 'lab-radio-03'}).json()['items'] == []
    assert client.get('/api/v1/alerts', params={'assetId': 'lab-radio-99'}).status_code == 404
