"""Contrato DC5 y endpoint /jobs: registra la prueba de diccionario sin exponer secretos."""

from datetime import datetime, timezone
from hashlib import sha256

from fastapi.testclient import TestClient

from backend.app import create_app


TOKEN = "test-only-token-with-at-least-32-characters"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
TEXT = {**AUTH, "Content-Type": "text/plain; charset=utf-8"}
SECRET_REF = sha256("ClaveSegura12".encode("utf-8")).hexdigest()


def setup_asset(client, scope="controlledCredentialTest"):
    client.post("/api/v1/networks", headers=AUTH, json={
        "assetId": "lab-radio-01", "ssid": "Laboratorio propio",
        "observedAt": datetime(2026, 12, 11, tzinfo=timezone.utc).isoformat(), "source": "manual",
    }).raise_for_status()
    dictionary = client.post("/api/v1/dictionaries?name=ensayo", headers=TEXT,
                             content=b"malaClave1\nClaveSegura12\n").json()
    permission = client.post("/api/v1/authorizations", headers=AUTH, json={
        "assetId": "lab-radio-01", "confirmed": True, "actorName": "Daniel", "scope": scope,
    }).json()
    return dictionary, permission


def job_body(dictionary, permission, **overrides):
    result = {"status": "completed", "recovered": True, "attempts": 2,
              "entriesTested": 2, "elapsedMs": 1234.5, "secretRef": SECRET_REF, "errorCode": None}
    result.update(overrides.pop("result", {}))
    body = {"assetId": "lab-radio-01", "authorizationId": permission["id"],
            "dictionaryId": dictionary["id"], "captureReferenceId": "3e7632f7-585a-445b-be89-a57bbd679b17",
            "result": result}
    body.update(overrides)
    return body


def test_job_records_time_and_result_without_exposing_the_secret(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        dictionary, permission = setup_asset(client)
        response = client.post("/api/v1/jobs", headers=AUTH, json=job_body(dictionary, permission))
        assert response.status_code == 201, response.text
        job = response.json()
        assert job["operation"] == "controlledCredentialTest"
        assert job["recovered"] is True and job["elapsedMs"] == 1234.5
        assert job["dictionaryRef"] == dictionary["sha256"]
        assert job["secretRef"] == SECRET_REF
        assert "ClaveSegura12" not in response.text
        listed = client.get("/api/v1/jobs", headers=AUTH).json()
        assert [item["id"] for item in listed["items"]] == [job["id"]]
        assert client.get(f"/api/v1/jobs/{job['id']}", headers=AUTH).json()["recovered"] is True


def test_job_requires_credential_test_scope(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        dictionary, permission = setup_asset(client, scope="controlledCapture")
        response = client.post("/api/v1/jobs", headers=AUTH, json=job_body(dictionary, permission))
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "authorization_invalid"


def test_job_rejects_removed_dictionary(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        dictionary, permission = setup_asset(client)
        client.delete(f"/api/v1/dictionaries/{dictionary['id']}", headers=AUTH)
        response = client.post("/api/v1/jobs", headers=AUTH, json=job_body(dictionary, permission))
        assert response.status_code == 409


def test_job_rejects_more_entries_than_the_dictionary(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        dictionary, permission = setup_asset(client)
        body = job_body(dictionary, permission,
                        result={"recovered": False, "secretRef": None, "entriesTested": 99, "attempts": 99})
        assert client.post("/api/v1/jobs", headers=AUTH, json=body).status_code == 422


def test_job_rejects_incoherent_recovered_result(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        dictionary, permission = setup_asset(client)
        body = job_body(dictionary, permission, result={"status": "failed", "errorCode": "x"})
        assert client.post("/api/v1/jobs", headers=AUTH, json=body).status_code == 422


def test_job_records_no_recovery(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        dictionary, permission = setup_asset(client)
        body = job_body(dictionary, permission,
                        result={"recovered": False, "secretRef": None, "attempts": 2, "entriesTested": 2})
        job = client.post("/api/v1/jobs", headers=AUTH, json=body).json()
        assert job["recovered"] is False and job["secretRef"] is None and job["status"] == "completed"
