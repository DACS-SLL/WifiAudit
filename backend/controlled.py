"""Validaciones y estados de pruebas controladas; no ejecuta operaciones WiFi."""

from dataclasses import dataclass
from hashlib import sha256
import re
from typing import Literal


MAX_DICTIONARY_BYTES = 64 * 1024
MAX_DICTIONARY_ENTRIES = 1000
MAX_ENTRY_CHARS = 128
MAX_JOB_SECONDS = 10 * 60

JobStatus = Literal[
    "pending", "running", "cancelRequested", "completed", "cancelled", "timedOut", "failed"
]


class DictionaryValidationError(ValueError):
    pass


class JobTransitionError(ValueError):
    pass


@dataclass(frozen=True)
class DictionaryMetadata:
    name: str
    byte_size: int
    entry_count: int
    sha256_hex: str


def validate_dictionary(name: str, content: bytes) -> DictionaryMetadata:
    """Inspecciona un conjunto local sin registrar ni devolver sus entradas."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,79}", name):
        raise DictionaryValidationError("El nombre debe tener 1–80 caracteres seguros.")
    if not isinstance(content, bytes) or not content:
        raise DictionaryValidationError("El archivo de ensayo está vacío.")
    if len(content) > MAX_DICTIONARY_BYTES:
        raise DictionaryValidationError("El archivo de ensayo supera 64 KiB.")
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise DictionaryValidationError("El archivo debe estar codificado en UTF-8.") from error
    entries = decoded.splitlines()
    if not entries:
        raise DictionaryValidationError("El archivo de ensayo está vacío.")
    if len(entries) > MAX_DICTIONARY_ENTRIES:
        raise DictionaryValidationError("El archivo supera 1000 entradas.")
    for entry in entries:
        if (not entry or len(entry) > MAX_ENTRY_CHARS
                or any(ord(character) < 32 or ord(character) == 127 for character in entry)):
            raise DictionaryValidationError("Hay una entrada vacía, extensa o con caracteres de control.")
    return DictionaryMetadata(name, len(content), len(entries), sha256(content).hexdigest())


_TRANSITIONS: dict[tuple[JobStatus, str], JobStatus] = {
    ("pending", "start"): "running",
    ("pending", "cancel"): "cancelled",
    ("pending", "fail"): "failed",
    ("pending", "timeout"): "timedOut",
    ("running", "finish"): "completed",
    ("running", "cancel"): "cancelRequested",
    ("running", "fail"): "failed",
    ("running", "timeout"): "timedOut",
    ("cancelRequested", "cancel"): "cancelRequested",
    ("cancelRequested", "acknowledgeCancel"): "cancelled",
    ("cancelRequested", "fail"): "failed",
    ("cancelRequested", "timeout"): "timedOut",
}


def next_job_status(current: JobStatus, event: str) -> JobStatus:
    if event == "cancel" and current in {"completed", "cancelled", "timedOut", "failed"}:
        return current
    try:
        return _TRANSITIONS[(current, event)]
    except KeyError as error:
        raise JobTransitionError("La transición del trabajo no es válida.") from error
