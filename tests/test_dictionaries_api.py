"""Gestión local de conjuntos de ensayo sin exponer su contenido."""

import sqlite3
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from backend.app import create_app


TOKEN = "test-only-token-with-at-least-32-characters"
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "text/plain; charset=utf-8"}
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def test_dictionary_lifecycle_keeps_content_private_and_removes_it(tmp_path):
    path = tmp_path / "lab.db"
    content = b"ensayoUno\nensayoDos\n"
    with TestClient(create_app(path, TOKEN)) as client:
        assert client.post("/api/v1/dictionaries?name=lab-01", content=content).status_code == 401
        response = client.post("/api/v1/dictionaries?name=lab-01", content=content, headers=HEADERS)
        assert response.status_code == 201, response.text
        record = response.json()
        assert record["byteSize"] == len(content)
        assert record["entryCount"] == 2
        assert "ensayoUno" not in response.text
        assert "content" not in record
        identity = record["id"]
        page = client.get("/api/v1/dictionaries", headers=HEADERS).json()
        assert [item["id"] for item in page["items"]] == [identity]
        assert client.get(f"/api/v1/dictionaries/{identity}", headers=HEADERS).status_code == 200
        removed = client.delete(f"/api/v1/dictionaries/{identity}", headers=HEADERS)
        assert removed.status_code == 200 and removed.json()["removedAt"]
        assert client.delete(f"/api/v1/dictionaries/{identity}", headers=HEADERS).status_code == 200
        assert client.get("/api/v1/dictionaries", headers=HEADERS).json()["items"] == []
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT content FROM dictionaries WHERE id = ?", (identity,)).fetchone()[0] is None


def test_dictionary_rejects_invalid_input_without_storage(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN)) as client:
        cases = [
            ("lab", b"", "text/plain", 422),
            ("lab", b"\xff", "text/plain", 422),
            ("lab", b"a" * (64 * 1024 + 1), "text/plain", 413),
            ("../private", b"valid", "text/plain", 422),
            ("lab", b"valid", "application/octet-stream", 422),
        ]
        for name, content, content_type, expected in cases:
            response = client.post(
                "/api/v1/dictionaries", params={"name": name}, content=content,
                headers={**HEADERS, "Content-Type": content_type},
            )
            assert response.status_code == expected, response.text
        assert client.get("/api/v1/dictionaries", headers=HEADERS).json()["items"] == []


def test_v2_database_migrates_without_losing_existing_assets(tmp_path):
    path = tmp_path / "previous.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE assets (assetId TEXT PRIMARY KEY, ssid TEXT NOT NULL)")
        connection.execute("INSERT INTO assets VALUES (?, ?)", ("lab-radio-01", "LABORATORIO"))
        connection.execute(
            "CREATE TABLE authorizations ("
            "id TEXT PRIMARY KEY, assetId TEXT NOT NULL, actorName TEXT NOT NULL, scope TEXT NOT NULL, "
            "grantedAt TEXT NOT NULL, expiresAt TEXT NOT NULL, revokedAt TEXT, UNIQUE(id, assetId))")
        connection.execute("PRAGMA user_version = 2")
    create_app(path, TOKEN)
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 7
        assert connection.execute("SELECT ssid FROM assets WHERE assetId = ?", ("lab-radio-01",)).fetchone()[0] == "LABORATORIO"
        assert connection.execute("SELECT COUNT(*) FROM dictionaries").fetchone()[0] == 0
        assert connection.execute("SELECT reason FROM authorizations").fetchall() == []


def test_controlled_permissions_require_known_radio_and_do_not_start_jobs(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", TOKEN), headers=AUTH) as client:
        body = {"assetId": "lab-radio-01", "confirmed": True,
                "actorName": "Operador sintético", "scope": "controlledCapture"}
        assert client.post("/api/v1/authorizations", json=body).status_code == 404
        observation = {"assetId": "lab-radio-01", "ssid": "LABORATORIO",
                       "observedAt": datetime.now(timezone.utc).isoformat(), "source": "synthetic"}
        assert client.post("/api/v1/networks", json=observation).status_code == 201
        for scope in ("controlledCapture", "controlledCredentialTest"):
            permission = client.post("/api/v1/authorizations", json={**body, "scope": scope})
            assert permission.status_code == 201
            assert permission.json()["scope"] == scope
        # /jobs existe, pero un cuerpo vacío se rechaza y no inicia ningún trabajo.
        assert client.post("/api/v1/jobs", json={}).status_code == 422
        assert client.get("/api/v1/jobs", headers=AUTH).json()["items"] == []
