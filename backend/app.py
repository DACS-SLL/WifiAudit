"""API local: metadatos y permisos; no ejecuta operaciones inalámbricas."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter
from uuid import uuid4
import json
import os
import secrets
import sqlite3

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.database import Database, insert
from backend.models import (
    Audit, AuditInput, AuditPage, Authorization, AuthorizationInput,
    ErrorResponse, Evaluation, Network, NetworkInput, NetworkPage,
)
from backend.rules import evaluate


def utc_now():
    return datetime.now(timezone.utc)


def fail(status, code, message):
    raise HTTPException(status, detail={"code": code, "message": message})


def require_row(connection, table, identity):
    row = connection.execute(f"SELECT * FROM {table} WHERE id = ?", (identity,)).fetchone()
    if row is None:
        fail(404, "not_found", "El registro solicitado no existe.")
    return dict(row)


def read_audit(row):
    record = dict(row)
    for field in ("networkSnapshot", "result"):
        record[field] = json.loads(record[field])
    return record


def create_app(db_path=None, token=None, clock=utc_now, evaluator=evaluate):
    token = token if token is not None else os.getenv("WIFIAUDIT_API_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("Configura WIFIAUDIT_API_TOKEN con al menos 32 caracteres aleatorios.")
    db_path = db_path or os.getenv("WIFIAUDIT_DB_PATH") or Path(__file__).resolve().parents[1] / "data" / "wifiaudit.db"
    database = Database(db_path)
    app = FastAPI(title="WiFiAudit · API local", version="0.1.0", responses={
        code: {"model": ErrorResponse} for code in (401, 403, 404, 422, 500, 503)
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
        return {"status": "ok", "mode": "localMetadataOnly", "version": "0.1.0"}

    dependencies = [Depends(authenticate)]
    prefix = "/api/v1"

    @app.post(prefix + "/networks", response_model=Network, status_code=201, dependencies=dependencies)
    def create_network(body: NetworkInput):
        record = {**body.model_dump(), "id": str(uuid4()), "createdAt": clock().isoformat()}
        with database.connect(write=True) as connection:
            insert(connection, "networks", record)
        return record

    @app.get(prefix + "/networks", response_model=NetworkPage, dependencies=dependencies)
    def list_networks(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM networks ORDER BY createdAt, id LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
        return {"items": [dict(row) for row in rows], "limit": limit, "offset": offset}

    @app.get(prefix + "/networks/{identity}", response_model=Network, dependencies=dependencies)
    def get_network(identity: str):
        with database.connect() as connection:
            return require_row(connection, "networks", identity)

    @app.post(prefix + "/networks/{identity}/authorizations", response_model=Authorization,
              status_code=201, dependencies=dependencies)
    def authorize(identity: str, body: AuthorizationInput):
        with database.connect(write=True) as connection:
            require_row(connection, "networks", identity)
            now = clock()
            record = {
                "id": str(uuid4()), "networkId": identity, "actorName": body.actorName,
                "scope": body.scope, "grantedAt": now.isoformat(),
                "expiresAt": (now + timedelta(minutes=body.validForMinutes)).isoformat(),
                "revokedAt": None,
            }
            insert(connection, "authorizations", record)
        return record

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

    @app.post(prefix + "/audits", response_model=Audit, status_code=201, dependencies=dependencies)
    def create_audit(body: AuditInput):
        with database.connect(write=True) as connection:
            network = require_row(connection, "networks", body.networkId)
            auth = connection.execute("SELECT * FROM authorizations WHERE id = ?",
                                      (body.authorizationId,)).fetchone()
            now = clock()
            if (auth is None or auth["networkId"] != body.networkId
                    or auth["scope"] != body.operation or auth["revokedAt"] is not None
                    or datetime.fromisoformat(auth["expiresAt"]) <= now
                    or datetime.fromisoformat(auth["grantedAt"]) > now):
                fail(403, "authorization_invalid", "El permiso no es válido para esta red u operación.")
            start = perf_counter()
            result = Evaluation.model_validate(evaluator(network)).model_dump()
            record = {
                "id": str(uuid4()), "networkId": body.networkId,
                "authorizationId": body.authorizationId, "operation": body.operation,
                "status": "completed", "startedAt": now.isoformat(),
                "finishedAt": clock().isoformat(), "durationMs": round((perf_counter() - start) * 1000, 3),
                "networkSnapshot": network, "result": result,
            }
            stored = {**record, "networkSnapshot": json.dumps(network), "result": json.dumps(result)}
            insert(connection, "audits", stored)
        return record

    @app.get(prefix + "/audits", response_model=AuditPage, dependencies=dependencies)
    def list_audits(networkId: str | None = None, limit: int = Query(50, ge=1, le=100),
                    offset: int = Query(0, ge=0)):
        with database.connect() as connection:
            if networkId is None:
                rows = connection.execute(
                    "SELECT * FROM audits ORDER BY startedAt DESC, id LIMIT ? OFFSET ?", (limit, offset)
                ).fetchall()
            else:
                require_row(connection, "networks", networkId)
                rows = connection.execute(
                    "SELECT * FROM audits WHERE networkId = ? ORDER BY startedAt DESC, id LIMIT ? OFFSET ?",
                    (networkId, limit, offset),
                ).fetchall()
        return {"items": [read_audit(row) for row in rows], "limit": limit, "offset": offset}

    @app.get(prefix + "/audits/{identity}", response_model=Audit, dependencies=dependencies)
    def get_audit(identity: str):
        with database.connect() as connection:
            return read_audit(require_row(connection, "audits", identity))

    return app
