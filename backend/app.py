"""API local: metadatos y permisos; no ejecuta operaciones inalámbricas."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter
from uuid import uuid4
import hashlib
import json
import os
import secrets
import sqlite3

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.database import Database, insert
from backend.controlled import DictionaryValidationError, MAX_DICTIONARY_BYTES, validate_dictionary
from backend.models import (
    Audit, AuditInput, AuditPage, Authorization, AuthorizationInput, AuthorizationPage,
    DictionaryPage, DictionaryRecord, ErrorResponse, Evaluation, Job, JobInput, JobPage,
    Network, NetworkInput, NetworkPage,
    SuspiciousAlert, SuspiciousAlertInput, SuspiciousAlertPage,
)
from backend.rules import evaluate
from backend.org_policy import (
    OrganizationPolicy, load as load_org_policy, template as policy_template, validate as validate_policy,
)
from backend import alert_policy


def utc_now():
    return datetime.now(timezone.utc)


def fail(status, code, message):
    raise HTTPException(status, detail={"code": code, "message": message})


def require_row(connection, table, identity):
    row = connection.execute(f"SELECT * FROM {table} WHERE id = ?", (identity,)).fetchone()
    if row is None:
        fail(404, "not_found", "El registro solicitado no existe.")
    return dict(row)


def latest_observation(connection, asset_id):
    row = connection.execute(
        "SELECT * FROM observations WHERE assetId = ? ORDER BY observedAt DESC, createdAt DESC, id DESC LIMIT 1",
        (asset_id,),
    ).fetchone()
    if row is None:
        fail(404, "not_found", "No hay medición para ese radio.")
    return dict(row)


def public_observation(row):
    return {key: value for key, value in row.items() if key not in {"id", "passiveAuthorizationId"}}


def public_dictionary(row):
    return {key: value for key, value in row.items() if key != "content"}


def read_alert(row):
    record = dict(row)
    record.pop("id", None)
    record.pop("authorizationId", None)
    record["indicators"] = json.loads(record["indicators"])
    record["limitations"] = json.loads(record["limitations"])
    return record


def valid_authorization(connection, authorization_id, asset_id, scope, now):
    row = connection.execute("SELECT * FROM authorizations WHERE id = ?", (authorization_id,)).fetchone()
    if (row is None or row["assetId"] != asset_id or row["scope"] != scope
            or row["revokedAt"] is not None or datetime.fromisoformat(row["expiresAt"]) <= now
            or datetime.fromisoformat(row["grantedAt"]) > now):
        fail(403, "authorization_invalid", "El permiso no es válido para este radio u operación.")
    return dict(row)


def read_audit(row):
    record = dict(row)
    record.pop("observationId", None)
    for field in ("networkSnapshot", "result"):
        record[field] = json.loads(record[field])
    return record


def read_job(row):
    record = dict(row)
    record["recovered"] = bool(record["recovered"])
    return record


def read_local_rules(connection):
    row = connection.execute("SELECT value FROM app_config WHERE key = 'evaluationRules'").fetchone()
    return json.loads(row["value"]) if row else None


def read_alert_indicators(connection):
    row = connection.execute("SELECT value FROM app_config WHERE key = 'alertIndicators'").fetchone()
    return json.loads(row["value"]) if row else None


SENSITIVE_SCOPES = {"controlledCapture", "controlledCredentialTest"}


def _chief_digest(salt, provided):
    return hashlib.sha256((salt + provided).encode("utf-8")).hexdigest()


def read_chief_hash(connection):
    row = connection.execute("SELECT value FROM app_config WHERE key = 'chiefTokenHash'").fetchone()
    return row["value"] if row else None


def verify_local_chief(connection, provided):
    stored = read_chief_hash(connection)
    if not stored or not provided:
        return False
    salt, _, digest = stored.partition("$")
    return bool(digest) and secrets.compare_digest(_chief_digest(salt, provided), digest)


def create_app(db_path=None, token=None, clock=utc_now, evaluator=evaluate):
    token = token if token is not None else os.getenv("WIFIAUDIT_API_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("Configura WIFIAUDIT_API_TOKEN con al menos 32 caracteres aleatorios.")
    installable_mode = os.getenv("WIFIAUDIT_INSTALLABLE_MODE") == "1"
    chief_token = os.getenv("WIFIAUDIT_CHIEF_TOKEN", "") if installable_mode else ""
    policy = None
    if installable_mode:
        if len(chief_token) < 32 or secrets.compare_digest(chief_token, token):
            raise RuntimeError("El modo instalable requiere una credencial del auditor jefe distinta del token de API.")
        policy_path = os.getenv("WIFIAUDIT_ORG_POLICY_PATH", "")
        if not policy_path:
            raise RuntimeError("El auditor jefe debe registrar una política antes de iniciar el modo instalable.")
        try:
            policy = load_org_policy(policy_path, chief_token)
        except ValueError as error:
            raise RuntimeError(f"Política de organización inválida: {error}") from error
        evaluator = policy.evaluate
    db_path = db_path or os.getenv("WIFIAUDIT_DB_PATH") or Path(__file__).resolve().parents[1] / "data" / "wifiaudit.db"
    database = Database(db_path)
    app = FastAPI(title="WiFiAudit · API local", version="0.3.1", responses={
        code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 413, 422, 500, 503)
    })
    bearer = HTTPBearer(auto_error=False)

    def authenticate(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if credentials is None or not secrets.compare_digest(
            credentials.credentials.encode("utf-8"), token.encode("utf-8")
        ):
            raise HTTPException(401, detail={
                "code": "authentication_required", "message": "Se requiere acceso local válido."
            }, headers={"WWW-Authenticate": "Bearer"})

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, error):
        detail = error.detail if isinstance(error.detail, dict) else {
            "code": "http_error", "message": "La solicitud no está disponible."
        }
        return JSONResponse({"error": detail}, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return JSONResponse({"error": {
            "code": "validation_error", "message": "Revisa los campos de la solicitud.",
            "fields": [".".join(str(part) for part in item["loc"]) for item in error.errors()],
        }}, status_code=422)

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request, error):
        return JSONResponse({"error": {
            "code": "storage_unavailable", "message": "No se pudo acceder al almacenamiento."
        }}, status_code=503)

    @app.exception_handler(Exception)
    async def unexpected_error(request, error):
        return JSONResponse({"error": {
            "code": "internal_error", "message": "La operación no pudo completarse."
        }}, status_code=500)

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "localMetadataOnly", "version": "0.3.1"}

    dependencies = [Depends(authenticate)]
    prefix = "/api/v1"

    @app.get(prefix + "/policy/status", dependencies=dependencies)
    def policy_status():
        with database.connect() as connection:
            chief_configured = read_chief_hash(connection) is not None
        return {
            "mode": "installable" if installable_mode else "demonstration",
            "organization": policy.payload["organization"] if policy else None,
            "rulesVersion": policy.payload["version"] if policy else "2.0.0",
            "chiefApprovalRequired": installable_mode,
            "chiefTokenConfigured": chief_configured,
            "gatedScopes": sorted(SENSITIVE_SCOPES),
        }

    @app.get(prefix + "/policy/rules", dependencies=dependencies)
    def get_policy_rules():
        if policy:
            return {"source": "signed", "editable": False, **policy.payload}
        with database.connect() as connection:
            stored = read_local_rules(connection)
        payload = stored or policy_template("Laboratorio local")
        return {"source": "local" if stored else "default", "editable": not installable_mode, **payload}

    @app.put(prefix + "/policy/rules", dependencies=dependencies)
    def put_policy_rules(body: dict):
        if installable_mode:
            fail(409, "policy_locked",
                 "En modo instalable, las reglas provienen de la política firmada del auditor jefe.")
        try:
            validate_policy(body)
        except ValueError as error:
            fail(422, "invalid_rules", str(error))
        with database.connect(write=True) as connection:
            connection.execute(
                "INSERT INTO app_config(key, value, updatedAt) VALUES('evaluationRules', ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updatedAt = excluded.updatedAt",
                (json.dumps(body, ensure_ascii=False), clock().isoformat()),
            )
        return {"source": "local", "editable": True, **body}

    @app.get(prefix + "/policy/chief-token", dependencies=dependencies)
    def chief_token_status():
        with database.connect() as connection:
            configured = read_chief_hash(connection) is not None
        return {"configured": configured, "managedExternally": installable_mode,
                "gatedScopes": sorted(SENSITIVE_SCOPES)}

    @app.put(prefix + "/policy/chief-token", dependencies=dependencies)
    def set_chief_token(body: dict):
        if installable_mode:
            fail(409, "policy_locked",
                 "En modo instalable, la credencial del auditor jefe se configura fuera de la aplicación.")
        new_token = str(body.get("token") or "").strip()
        current = str(body.get("currentToken") or "").strip()
        with database.connect(write=True) as connection:
            if read_chief_hash(connection) is not None and not verify_local_chief(connection, current):
                fail(403, "chief_token_mismatch", "La credencial actual del auditor jefe no coincide.")
            if not new_token:
                connection.execute("DELETE FROM app_config WHERE key = 'chiefTokenHash'")
                return {"configured": False}
            if len(new_token) < 12:
                fail(422, "weak_chief_token", "La credencial del auditor jefe debe tener al menos 12 caracteres.")
            salt = secrets.token_hex(8)
            connection.execute(
                "INSERT INTO app_config(key, value, updatedAt) VALUES('chiefTokenHash', ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updatedAt = excluded.updatedAt",
                (f"{salt}${_chief_digest(salt, new_token)}", clock().isoformat()),
            )
        return {"configured": True}

    @app.get(prefix + "/policy/alert-indicators", dependencies=dependencies)
    def get_alert_indicators():
        with database.connect() as connection:
            stored = read_alert_indicators(connection)
        payload = stored or alert_policy.template()
        return {"source": "local" if stored else "default", "editable": True, **payload}

    @app.put(prefix + "/policy/alert-indicators", dependencies=dependencies)
    def put_alert_indicators(body: dict):
        try:
            alert_policy.validate(body)
        except ValueError as error:
            fail(422, "invalid_alert_indicators", str(error))
        with database.connect(write=True) as connection:
            connection.execute(
                "INSERT INTO app_config(key, value, updatedAt) VALUES('alertIndicators', ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updatedAt = excluded.updatedAt",
                (json.dumps(body, ensure_ascii=False), clock().isoformat()),
            )
        return {"source": "local", "editable": True, **body}

    @app.post(prefix + "/dictionaries", response_model=DictionaryRecord,
              status_code=201, dependencies=dependencies,
              openapi_extra={"requestBody": {"required": True, "content": {
                  "text/plain": {"schema": {"type": "string", "format": "binary"}}
              }}})
    async def create_dictionary(request: Request, name: str = Query(min_length=1, max_length=80)):
        if request.headers.get("content-type", "").split(";", 1)[0].lower() != "text/plain":
            fail(422, "invalid_dictionary", "Envía un archivo de texto UTF-8.")
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > MAX_DICTIONARY_BYTES:
                fail(413, "dictionary_too_large", "El archivo de ensayo supera 64 KiB.")
            content.extend(chunk)
        try:
            metadata = validate_dictionary(name, bytes(content))
        except DictionaryValidationError as error:
            fail(422, "invalid_dictionary", str(error))
        record = {
            "id": str(uuid4()), "name": metadata.name, "byteSize": metadata.byte_size,
            "entryCount": metadata.entry_count, "sha256": metadata.sha256_hex,
            "createdAt": clock().isoformat(), "removedAt": None, "content": bytes(content),
        }
        with database.connect(write=True) as connection:
            insert(connection, "dictionaries", record)
        return public_dictionary(record)

    @app.get(prefix + "/dictionaries", response_model=DictionaryPage, dependencies=dependencies)
    def list_dictionaries(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            rows = connection.execute(
                "SELECT id, name, byteSize, entryCount, sha256, createdAt, removedAt "
                "FROM dictionaries WHERE removedAt IS NULL ORDER BY createdAt DESC, id "
                "LIMIT ? OFFSET ?", (limit, offset),
            ).fetchall()
        return {"items": [dict(row) for row in rows], "limit": limit, "offset": offset}

    @app.get(prefix + "/dictionaries/{identity}", response_model=DictionaryRecord,
             dependencies=dependencies)
    def get_dictionary(identity: str):
        with database.connect() as connection:
            return public_dictionary(require_row(connection, "dictionaries", identity))

    @app.delete(prefix + "/dictionaries/{identity}", response_model=DictionaryRecord,
                dependencies=dependencies)
    def remove_dictionary(identity: str):
        with database.connect(write=True) as connection:
            record = require_row(connection, "dictionaries", identity)
            if record["removedAt"] is None:
                record["removedAt"] = clock().isoformat()
                record["content"] = None
                connection.execute(
                    "UPDATE dictionaries SET removedAt = ?, content = NULL WHERE id = ?",
                    (record["removedAt"], identity),
                )
        return public_dictionary(record)

    @app.post(prefix + "/networks", response_model=Network, status_code=201, dependencies=dependencies)
    def create_network(body: NetworkInput):
        now = clock()
        if body.observedAt > now + timedelta(minutes=5):
            fail(422, "invalid_observed_at", "La medición tiene una fecha futura incoherente.")
        if body.source == "detected" and now - body.observedAt > timedelta(hours=24):
            fail(422, "invalid_observed_at", "La medición detectada es demasiado antigua.")
        record = body.model_dump(mode="json")
        record["observedAt"] = body.observedAt.isoformat()
        authorization_id = record.pop("passiveAuthorizationId")
        record.update(id=str(uuid4()), createdAt=now.isoformat())
        with database.connect(write=True) as connection:
            if body.source == "detected":
                valid_authorization(connection, authorization_id, body.assetId, "passiveDiscovery", now)
            asset = connection.execute("SELECT ssid FROM assets WHERE assetId = ?", (body.assetId,)).fetchone()
            if asset and asset["ssid"] != body.ssid:
                fail(409, "asset_identity_conflict", "El radio tiene otro SSID registrado; requiere revisión.")
            if not asset:
                insert(connection, "assets", {"assetId": body.assetId, "ssid": body.ssid})
            insert(connection, "observations", record)
        return public_observation(record)

    @app.get(prefix + "/networks", response_model=NetworkPage, dependencies=dependencies)
    def list_networks(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            assets = connection.execute(
                "SELECT assetId FROM assets ORDER BY assetId LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
            rows = [latest_observation(connection, row["assetId"]) for row in assets]
        return {"items": [public_observation(row) for row in rows], "limit": limit, "offset": offset}

    @app.get(prefix + "/networks/{identity}", response_model=Network, dependencies=dependencies)
    def get_network(identity: str):
        with database.connect() as connection:
            return public_observation(latest_observation(connection, identity))

    @app.get(prefix + "/networks/{identity}/observations", response_model=NetworkPage, dependencies=dependencies)
    def list_observations(identity: str, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            latest_observation(connection, identity)
            rows = connection.execute(
                "SELECT * FROM observations WHERE assetId = ? ORDER BY observedAt DESC, createdAt DESC, id DESC LIMIT ? OFFSET ?",
                (identity, limit, offset),
            ).fetchall()
        return {"items": [public_observation(dict(row)) for row in rows], "limit": limit, "offset": offset}

    @app.post(prefix + "/alerts", response_model=SuspiciousAlert,
              status_code=201, dependencies=dependencies)
    def create_alert(body: SuspiciousAlertInput):
        now = clock()
        if body.observedAt > now + timedelta(minutes=5) or now - body.observedAt > timedelta(hours=24):
            fail(422, "invalid_observed_at", "La alerta no corresponde a una observación reciente.")
        record = body.model_dump(mode="json")
        authorization_id = record.pop("passiveAuthorizationId")
        record["observedAt"] = body.observedAt.isoformat()
        record.update(id=str(uuid4()), authorizationId=authorization_id, createdAt=now.isoformat())
        stored = {
            **record,
            "indicators": json.dumps(record["indicators"]),
            "limitations": json.dumps(record["limitations"]),
        }
        with database.connect(write=True) as connection:
            latest_observation(connection, body.assetId)
            valid_authorization(connection, authorization_id, body.assetId, "passiveDiscovery", now)
            insert(connection, "alerts", stored)
        return read_alert(stored)

    @app.get(prefix + "/alerts", response_model=SuspiciousAlertPage, dependencies=dependencies)
    def list_alerts(assetId: str | None = None, limit: int = Query(50, ge=1, le=100),
                    offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            if assetId is None:
                rows = connection.execute(
                    "SELECT * FROM alerts ORDER BY observedAt DESC, createdAt DESC, id LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            else:
                latest_observation(connection, assetId)
                rows = connection.execute(
                    "SELECT * FROM alerts WHERE assetId = ? "
                    "ORDER BY observedAt DESC, createdAt DESC, id LIMIT ? OFFSET ?",
                    (assetId, limit, offset),
                ).fetchall()
        return {"items": [read_alert(row) for row in rows], "limit": limit, "offset": offset}

    @app.post(prefix + "/authorizations", response_model=Authorization,
              status_code=201, dependencies=dependencies)
    def authorize(body: AuthorizationInput,
                  chief_credential: str | None = Header(default=None, alias="X-WiFiAudit-Chief-Token")):
        with database.connect(write=True) as connection:
            if installable_mode:
                if chief_credential is None or not secrets.compare_digest(chief_credential, chief_token):
                    fail(403, "chief_approval_required", "La autorización requiere la credencial del auditor jefe.")
            elif body.scope in SENSITIVE_SCOPES and read_chief_hash(connection) is not None:
                if not verify_local_chief(connection, chief_credential):
                    fail(403, "chief_approval_required",
                         "Este alcance requiere la credencial del auditor jefe configurada en el laboratorio.")
            if body.scope != "passiveDiscovery":
                latest_observation(connection, body.assetId)
            now = clock()
            record = {
                "id": str(uuid4()), "assetId": body.assetId, "actorName": body.actorName,
                "scope": body.scope, "grantedAt": now.isoformat(),
                "expiresAt": (now + timedelta(minutes=body.validForMinutes)).isoformat(),
                "revokedAt": None, "reason": body.reason.strip(),
            }
            insert(connection, "authorizations", record)
        return record

    @app.get(prefix + "/authorizations", response_model=AuthorizationPage, dependencies=dependencies)
    def list_authorizations(assetId: str | None = None, limit: int = Query(50, ge=1, le=100),
                            offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            where, params = ("WHERE assetId = ?", [assetId]) if assetId else ("", [])
            rows = connection.execute(
                f"SELECT * FROM authorizations {where} ORDER BY grantedAt DESC, id DESC LIMIT ? OFFSET ?",
                [*params, limit, offset]).fetchall()
        return {"items": [dict(row) for row in rows], "limit": limit, "offset": offset}

    @app.post(prefix + "/authorizations/{identity}/revoke", response_model=Authorization,
              dependencies=dependencies)
    def revoke(identity: str):
        with database.connect(write=True) as connection:
            record = require_row(connection, "authorizations", identity)
            if record["revokedAt"] is None:
                record["revokedAt"] = clock().isoformat()
                connection.execute("UPDATE authorizations SET revokedAt = ? WHERE id = ?",
                                   (record["revokedAt"], identity))
        return record

    @app.get(prefix + "/authorizations/{identity}/validity", response_model=Authorization,
             dependencies=dependencies)
    def check_authorization(identity: str, assetId: str,
                            scope: str = "passiveDiscovery"):
        if scope not in {
            "passiveDiscovery", "configurationAssessment",
            "controlledCapture", "controlledCredentialTest",
        }:
            fail(422, "invalid_scope", "El alcance solicitado no es válido.")
        with database.connect() as connection:
            return valid_authorization(connection, identity, assetId, scope, clock())

    @app.post(prefix + "/audits", response_model=Audit, status_code=201, dependencies=dependencies)
    def create_audit(body: AuditInput):
        with database.connect(write=True) as connection:
            network = latest_observation(connection, body.assetId)
            now = clock()
            valid_authorization(connection, body.authorizationId, body.assetId, body.operation, now)
            start = perf_counter()
            local_rules = None if installable_mode else read_local_rules(connection)
            evaluation = OrganizationPolicy(local_rules).evaluate(network) if local_rules else evaluator(network)
            result = Evaluation.model_validate(evaluation).model_dump()
            record = {
                "id": str(uuid4()), "assetId": body.assetId,
                "authorizationId": body.authorizationId, "operation": body.operation,
                "status": "completed", "startedAt": now.isoformat(),
                "finishedAt": clock().isoformat(), "durationMs": round((perf_counter() - start) * 1000, 3),
                "networkSnapshot": public_observation(network), "result": result,
            }
            stored = {**record, "observationId": network["id"],
                      "networkSnapshot": json.dumps(record["networkSnapshot"]), "result": json.dumps(result)}
            insert(connection, "audits", stored)
        return record

    @app.get(prefix + "/audits", response_model=AuditPage, dependencies=dependencies)
    def list_audits(assetId: str | None = None, limit: int = Query(50, ge=1, le=100),
                    offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            if assetId is None:
                rows = connection.execute(
                    "SELECT * FROM audits ORDER BY startedAt DESC, id LIMIT ? OFFSET ?", (limit, offset)
                ).fetchall()
            else:
                latest_observation(connection, assetId)
                rows = connection.execute(
                    "SELECT * FROM audits WHERE assetId = ? ORDER BY startedAt DESC, id LIMIT ? OFFSET ?",
                    (assetId, limit, offset),
                ).fetchall()
        return {"items": [read_audit(row) for row in rows], "limit": limit, "offset": offset}

    @app.get(prefix + "/audits/{identity}", response_model=Audit, dependencies=dependencies)
    def get_audit(identity: str):
        with database.connect() as connection:
            return read_audit(require_row(connection, "audits", identity))

    @app.post(prefix + "/jobs", response_model=Job, status_code=201, dependencies=dependencies)
    def create_job(body: JobInput):
        with database.connect(write=True) as connection:
            now = clock()
            valid_authorization(connection, body.authorizationId, body.assetId,
                                "controlledCredentialTest", now)
            dictionary = require_row(connection, "dictionaries", body.dictionaryId)
            if dictionary["removedAt"] is not None:
                fail(409, "dictionary_removed",
                     "El diccionario fue retirado; registra la prueba con uno vigente.")
            if body.result.entriesTested > dictionary["entryCount"]:
                fail(422, "entries_exceed_dictionary",
                     "entriesTested supera el tamaño del diccionario.")
            record = {
                "id": str(uuid4()), "assetId": body.assetId,
                "authorizationId": body.authorizationId, "operation": body.operation,
                "dictionaryId": body.dictionaryId, "dictionaryRef": dictionary["sha256"],
                "captureReferenceId": body.captureReferenceId, "status": body.result.status,
                "recovered": 1 if body.result.recovered else 0,
                "attempts": body.result.attempts, "entriesTested": body.result.entriesTested,
                "elapsedMs": body.result.elapsedMs, "secretRef": body.result.secretRef,
                "errorCode": body.result.errorCode, "createdAt": now.isoformat(),
            }
            insert(connection, "jobs", record)
        return read_job(record)

    @app.get(prefix + "/jobs", response_model=JobPage, dependencies=dependencies)
    def list_jobs(assetId: str | None = None, limit: int = Query(50, ge=1, le=100),
                  offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            if assetId is None:
                rows = connection.execute(
                    "SELECT * FROM jobs ORDER BY createdAt DESC, id LIMIT ? OFFSET ?", (limit, offset)
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM jobs WHERE assetId = ? ORDER BY createdAt DESC, id LIMIT ? OFFSET ?",
                    (assetId, limit, offset),
                ).fetchall()
        return {"items": [read_job(row) for row in rows], "limit": limit, "offset": offset}

    @app.get(prefix + "/jobs/{identity}", response_model=Job, dependencies=dependencies)
    def get_job(identity: str):
        with database.connect() as connection:
            return read_job(require_row(connection, "jobs", identity))

    return app
