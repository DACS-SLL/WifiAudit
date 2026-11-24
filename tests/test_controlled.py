"""Pruebas de límites y transición antes de conectar un ejecutor real."""

import pytest

from backend.controlled import (
    DictionaryValidationError, JobTransitionError,
    MAX_DICTIONARY_BYTES, next_job_status, validate_dictionary,
)


def test_dictionary_metadata_without_exposing_entries():
    content = "ensayoUno\nensayoDos\n".encode("utf-8-sig")
    result = validate_dictionary("lab-01", content)
    assert result.byte_size == len(content)
    assert result.entry_count == 2
    assert len(result.sha256_hex) == 64
    assert "ensayoUno" not in repr(result)


@pytest.mark.parametrize("name,content", [
    ("../secreto", b"ensayo"),
    ("lab", b""),
    ("lab", b"a" * (MAX_DICTIONARY_BYTES + 1)),
    ("lab", b"\x00\xff"),
    ("lab", b"a\n\n b"),
    ("lab", b"a" * 129),
    ("lab", ("a\n" * 1001).encode()),
], ids=["nombre-invalido", "vacio", "archivo-excesivo", "utf8-invalido", "linea-vacia", "entrada-larga", "demasiadas-entradas"])
def test_dictionary_rejects_invalid_or_excessive_input(name, content):
    with pytest.raises(DictionaryValidationError):
        validate_dictionary(name, content)


def test_job_states_and_idempotent_cancellation():
    assert next_job_status("pending", "cancel") == "cancelled"
    assert next_job_status("pending", "start") == "running"
    assert next_job_status("running", "cancel") == "cancelRequested"
    assert next_job_status("cancelRequested", "acknowledgeCancel") == "cancelled"
    assert next_job_status("cancelled", "cancel") == "cancelled"
    assert next_job_status("running", "timeout") == "timedOut"
    with pytest.raises(JobTransitionError):
        next_job_status("completed", "start")
