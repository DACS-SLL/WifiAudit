"""Motor de prueba de diccionario WPA2 (RF06); usa crypto real sin red ni captura."""

from hashlib import pbkdf2_hmac, sha256

import pytest

from motor_wifi.credential_test import (
    CredentialTestError, CredentialTestService, Handshake, Wpa2DictionaryProvider,
    pairwise_mic, passphrase_matches,
)


def make_handshake(passphrase, ssid="lab-ssid-propia", version=2):
    ap = bytes.fromhex("02000000aa01")
    client = bytes.fromhex("02000000bb02")
    anonce = bytes(range(32))
    snonce = bytes(range(32, 64))
    eapol = bytes(range(99))  # trama arbitraria con MIC a ceros; su contenido no importa al roundtrip.
    base = Handshake(ssid, ap, client, anonce, snonce, eapol, b"\x00" * 16, version)
    pmk = pbkdf2_hmac("sha1", passphrase.encode("utf-8"), ssid.encode("utf-8"), 4096, 32)
    return Handshake(ssid, ap, client, anonce, snonce, eapol, pairwise_mic(pmk, base), version)


def test_matches_correct_passphrase_and_rejects_others():
    handshake = make_handshake("ClaveSegura12")
    assert passphrase_matches(handshake, "ClaveSegura12") is True
    assert passphrase_matches(handshake, "otraClave99") is False


def test_matches_supports_tkip_descriptor_version_one():
    handshake = make_handshake("ClaveSegura12", version=1)
    assert passphrase_matches(handshake, "ClaveSegura12") is True
    assert passphrase_matches(handshake, "ClaveSegura13") is False


def test_too_short_or_long_passphrase_never_matches():
    handshake = make_handshake("ClaveSegura12")
    assert passphrase_matches(handshake, "corta7") is False
    assert passphrase_matches(handshake, "x" * 64) is False


def test_service_recovers_and_does_not_expose_the_passphrase():
    handshake = make_handshake("ClaveSegura12")
    outcome = CredentialTestService(Wpa2DictionaryProvider()).run(
        handshake, ["malaClave1", "ClaveSegura12", "no-usada"]
    )
    assert outcome.status == "completed" and outcome.recovered is True
    assert outcome.attempts == 2 and outcome.entries_tested == 2
    assert outcome.secret_ref == sha256("ClaveSegura12".encode("utf-8")).hexdigest()
    assert "ClaveSegura12" not in repr(outcome)


def test_service_reports_exhausted_dictionary_without_recovery():
    handshake = make_handshake("ClaveSegura12")
    outcome = CredentialTestService(Wpa2DictionaryProvider()).run(
        handshake, ["unoNoVale", "dosNoVale"]
    )
    assert outcome.status == "completed" and outcome.recovered is False
    assert outcome.secret_ref is None and outcome.attempts == 2


def test_service_reports_elapsed_time_and_honours_timeout():
    handshake = make_handshake("ClaveSegura12")
    ticks = iter([0.0, 0.5, 2.0, 2.0])  # inicio · check iter1 · check iter2 (vencido) · elapsed
    service = CredentialTestService(Wpa2DictionaryProvider(), clock=lambda: next(ticks), timeout_seconds=1)
    outcome = service.run(handshake, ["noVale0001", "noVale0002", "ClaveSegura12"])
    assert outcome.status == "timedOut" and outcome.recovered is False
    assert outcome.attempts == 1 and outcome.elapsed_ms == 2000.0


def test_provider_failure_is_a_sanitized_failed_job():
    class Boom:
        def matches(self, handshake, passphrase):
            raise RuntimeError("fallo del proveedor")

    outcome = CredentialTestService(Boom()).run(make_handshake("ClaveSegura12"), ["aClave1234"])
    assert outcome.status == "failed" and outcome.error_code == "recoveryProviderFailed"
    assert outcome.recovered is False and outcome.secret_ref is None


def test_handshake_rejects_malformed_addresses():
    with pytest.raises(CredentialTestError):
        Handshake("ssid", b"\x00" * 5, b"\x00" * 6, bytes(32), bytes(32), b"frame", b"\x00" * 16, 2)
