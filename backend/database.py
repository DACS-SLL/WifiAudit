"""Persistencia SQLite con transacciones y cierre explícito de conexiones."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3


SCHEMA = """
CREATE TABLE networks (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, channel INTEGER, signalDbm REAL,
    protocol TEXT, cipher TEXT, authentication TEXT, source TEXT NOT NULL,
    note TEXT NOT NULL, createdAt TEXT NOT NULL
);
CREATE TABLE authorizations (
    id TEXT PRIMARY KEY, networkId TEXT NOT NULL REFERENCES networks(id),
    actorName TEXT NOT NULL, scope TEXT NOT NULL, grantedAt TEXT NOT NULL,
    expiresAt TEXT NOT NULL, revokedAt TEXT,
    UNIQUE(id, networkId)
);
CREATE TABLE audits (
    id TEXT PRIMARY KEY, networkId TEXT NOT NULL REFERENCES networks(id),
    authorizationId TEXT NOT NULL, operation TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status = 'completed'),
    startedAt TEXT NOT NULL, finishedAt TEXT NOT NULL, durationMs REAL NOT NULL,
    networkSnapshot TEXT NOT NULL, result TEXT NOT NULL,
    FOREIGN KEY(authorizationId, networkId) REFERENCES authorizations(id, networkId)
);
CREATE INDEX audits_network_date ON audits(networkId, startedAt);
PRAGMA user_version = 1;
"""


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                connection.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nCOMMIT;")
            elif version != 1:
                raise RuntimeError("Versión SQLite no compatible; se requiere una migración.")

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
