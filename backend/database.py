"""Persistencia SQLite con transacciones y cierre explícito de conexiones."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3


SCHEMA = """
CREATE TABLE assets (
    assetId TEXT PRIMARY KEY, ssid TEXT NOT NULL
);
CREATE TABLE observations (
    id TEXT PRIMARY KEY, assetId TEXT NOT NULL REFERENCES assets(assetId),
    ssid TEXT NOT NULL, channel INTEGER, signalPercent INTEGER, signalDbm REAL,
    wifiStandard TEXT, securityProtocol TEXT, cipher TEXT, authentication TEXT,
    observedAt TEXT NOT NULL, createdAt TEXT NOT NULL, source TEXT NOT NULL,
    note TEXT NOT NULL
);
CREATE INDEX observations_asset_date ON observations(assetId, observedAt DESC, createdAt DESC);
CREATE TABLE authorizations (
    id TEXT PRIMARY KEY, assetId TEXT NOT NULL,
    actorName TEXT NOT NULL, scope TEXT NOT NULL, grantedAt TEXT NOT NULL,
    expiresAt TEXT NOT NULL, revokedAt TEXT, reason TEXT NOT NULL DEFAULT '',
    UNIQUE(id, assetId)
);
CREATE TABLE audits (
    id TEXT PRIMARY KEY, assetId TEXT NOT NULL REFERENCES assets(assetId),
    observationId TEXT NOT NULL REFERENCES observations(id),
    authorizationId TEXT NOT NULL, operation TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status = 'completed'),
    startedAt TEXT NOT NULL, finishedAt TEXT NOT NULL, durationMs REAL NOT NULL,
    networkSnapshot TEXT NOT NULL, result TEXT NOT NULL,
    FOREIGN KEY(authorizationId, assetId) REFERENCES authorizations(id, assetId)
);
CREATE INDEX audits_asset_date ON audits(assetId, startedAt);
CREATE TABLE dictionaries (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, byteSize INTEGER NOT NULL,
    entryCount INTEGER NOT NULL, sha256 TEXT NOT NULL, createdAt TEXT NOT NULL,
    removedAt TEXT, content BLOB
);
CREATE INDEX dictionaries_active_date ON dictionaries(removedAt, createdAt DESC);
CREATE TABLE alerts (
    id TEXT PRIMARY KEY, assetId TEXT NOT NULL REFERENCES assets(assetId),
    authorizationId TEXT NOT NULL, observedAt TEXT NOT NULL, createdAt TEXT NOT NULL,
    level TEXT NOT NULL CHECK(level IN ('review', 'suspicious')),
    score INTEGER NOT NULL, radioRef TEXT NOT NULL, indicators TEXT NOT NULL,
    explanation TEXT NOT NULL, limitations TEXT NOT NULL,
    FOREIGN KEY(authorizationId, assetId) REFERENCES authorizations(id, assetId)
);
CREATE INDEX alerts_asset_date ON alerts(assetId, observedAt DESC, createdAt DESC);
CREATE TABLE jobs (
    id TEXT PRIMARY KEY, assetId TEXT NOT NULL REFERENCES assets(assetId),
    authorizationId TEXT NOT NULL,
    operation TEXT NOT NULL CHECK(operation = 'controlledCredentialTest'),
    dictionaryId TEXT NOT NULL REFERENCES dictionaries(id),
    dictionaryRef TEXT NOT NULL, captureReferenceId TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('completed', 'failed', 'timedOut', 'cancelled')),
    recovered INTEGER NOT NULL CHECK(recovered IN (0, 1)),
    attempts INTEGER NOT NULL, entriesTested INTEGER NOT NULL, elapsedMs REAL NOT NULL,
    secretRef TEXT, errorCode TEXT, createdAt TEXT NOT NULL,
    FOREIGN KEY(authorizationId, assetId) REFERENCES authorizations(id, assetId)
);
CREATE INDEX jobs_asset_date ON jobs(assetId, createdAt DESC);
CREATE TABLE app_config (
    key TEXT PRIMARY KEY, value TEXT NOT NULL, updatedAt TEXT NOT NULL
);
PRAGMA user_version = 7;
"""

MIGRATE_V2_TO_V3 = """
CREATE TABLE dictionaries (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, byteSize INTEGER NOT NULL,
    entryCount INTEGER NOT NULL, sha256 TEXT NOT NULL, createdAt TEXT NOT NULL,
    removedAt TEXT, content BLOB
);
CREATE INDEX dictionaries_active_date ON dictionaries(removedAt, createdAt DESC);
PRAGMA user_version = 3;
"""

MIGRATE_V3_TO_V4 = """
CREATE TABLE alerts (
    id TEXT PRIMARY KEY, assetId TEXT NOT NULL REFERENCES assets(assetId),
    authorizationId TEXT NOT NULL, observedAt TEXT NOT NULL, createdAt TEXT NOT NULL,
    level TEXT NOT NULL CHECK(level IN ('review', 'suspicious')),
    score INTEGER NOT NULL, radioRef TEXT NOT NULL, indicators TEXT NOT NULL,
    explanation TEXT NOT NULL, limitations TEXT NOT NULL,
    FOREIGN KEY(authorizationId, assetId) REFERENCES authorizations(id, assetId)
);
CREATE INDEX alerts_asset_date ON alerts(assetId, observedAt DESC, createdAt DESC);
PRAGMA user_version = 4;
"""

MIGRATE_V4_TO_V5 = """
CREATE TABLE jobs (
    id TEXT PRIMARY KEY, assetId TEXT NOT NULL REFERENCES assets(assetId),
    authorizationId TEXT NOT NULL,
    operation TEXT NOT NULL CHECK(operation = 'controlledCredentialTest'),
    dictionaryId TEXT NOT NULL REFERENCES dictionaries(id),
    dictionaryRef TEXT NOT NULL, captureReferenceId TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('completed', 'failed', 'timedOut', 'cancelled')),
    recovered INTEGER NOT NULL CHECK(recovered IN (0, 1)),
    attempts INTEGER NOT NULL, entriesTested INTEGER NOT NULL, elapsedMs REAL NOT NULL,
    secretRef TEXT, errorCode TEXT, createdAt TEXT NOT NULL,
    FOREIGN KEY(authorizationId, assetId) REFERENCES authorizations(id, assetId)
);
CREATE INDEX jobs_asset_date ON jobs(assetId, createdAt DESC);
PRAGMA user_version = 5;
"""

MIGRATE_V5_TO_V6 = """
CREATE TABLE app_config (
    key TEXT PRIMARY KEY, value TEXT NOT NULL, updatedAt TEXT NOT NULL
);
PRAGMA user_version = 6;
"""

MIGRATE_V6_TO_V7 = """
ALTER TABLE authorizations ADD COLUMN reason TEXT NOT NULL DEFAULT '';
PRAGMA user_version = 7;
"""


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                connection.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nCOMMIT;")
                version = 7
            if version == 2:
                connection.executescript("BEGIN IMMEDIATE;\n" + MIGRATE_V2_TO_V3 + "\nCOMMIT;")
                version = 3
            if version == 3:
                connection.executescript("BEGIN IMMEDIATE;\n" + MIGRATE_V3_TO_V4 + "\nCOMMIT;")
                version = 4
            if version == 4:
                connection.executescript("BEGIN IMMEDIATE;\n" + MIGRATE_V4_TO_V5 + "\nCOMMIT;")
                version = 5
            if version == 5:
                connection.executescript("BEGIN IMMEDIATE;\n" + MIGRATE_V5_TO_V6 + "\nCOMMIT;")
                version = 6
            if version == 6:
                connection.executescript("BEGIN IMMEDIATE;\n" + MIGRATE_V6_TO_V7 + "\nCOMMIT;")
                version = 7
            if version != 7:
                raise RuntimeError("Base anterior no compatible; respáldala y migra explícitamente al esquema 7.")

    @contextmanager
    def connect(self, write=False):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            if write:
                connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()


def insert(connection, table, record):
    # table y nombres provienen exclusivamente del código y modelos, nunca de SQL del cliente.
    columns = ", ".join(record)
    placeholders = ", ".join("?" for _ in record)
    connection.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", tuple(record.values())
    )
