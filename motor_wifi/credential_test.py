"""Prueba de diccionario controlada (RF06) sobre un handshake WPA2 propio.

Opera solo con material ya capturado de un escenario propio y autorizado
(`controlledCredentialTest`). No captura tráfico, no inyecta ni desconecta a nadie.
El resultado es saneado: informa tiempo y si hubo recuperación, nunca la contraseña.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import pbkdf2_hmac, sha256
from time import monotonic
from typing import Iterable, Protocol
import hashlib
import hmac


MAX_CREDENTIAL_TEST_SECONDS = 10 * 60


class CredentialTestError(ValueError):
    pass


@dataclass(frozen=True)
class Handshake:
    """Material mínimo del four-way handshake de un radio propio.

    `eapol_frame` es la trama EAPOL-Key (normalmente el mensaje 2) con el campo MIC
    puesto a ceros; `mic` es el MIC observado. Las direcciones son privadas y no se
    publican en ningún resultado.
    """

    ssid: str
    ap_mac: bytes
    client_mac: bytes
    anonce: bytes
    snonce: bytes
    eapol_frame: bytes
    mic: bytes
    key_version: int

    def __post_init__(self):
        if not self.ssid or len(self.ssid.encode("utf-8")) > 32:
            raise CredentialTestError("SSID inválido para el cálculo de PMK.")
        for label, value, size in (
            ("ap_mac", self.ap_mac, 6), ("client_mac", self.client_mac, 6),
            ("anonce", self.anonce, 32), ("snonce", self.snonce, 32),
        ):
            if not isinstance(value, (bytes, bytearray)) or len(value) != size:
                raise CredentialTestError(f"{label} debe tener {size} bytes.")
        if self.key_version not in (1, 2):
            raise CredentialTestError("Solo se admiten descriptores de clave WPA/WPA2 (versión 1 o 2).")
        if not isinstance(self.mic, (bytes, bytearray)) or len(self.mic) != 16:
            raise CredentialTestError("El MIC observado debe tener 16 bytes.")
        if not isinstance(self.eapol_frame, (bytes, bytearray)) or not self.eapol_frame:
            raise CredentialTestError("La trama EAPOL no puede estar vacía.")


def _prf(key: bytes, label: bytes, data: bytes, length_bytes: int) -> bytes:
    """PRF de IEEE 802.11i basada en HMAC-SHA1."""
    output = b""
    counter = 0
    while len(output) < length_bytes:
        output += hmac.new(key, label + b"\x00" + data + bytes([counter]), hashlib.sha1).digest()
        counter += 1
    return output[:length_bytes]


def pairwise_mic(pmk: bytes, handshake: Handshake) -> bytes:
    """Deriva el KCK y calcula el MIC esperado de la trama EAPOL."""
    data = (
        min(handshake.ap_mac, handshake.client_mac)
        + max(handshake.ap_mac, handshake.client_mac)
        + min(handshake.anonce, handshake.snonce)
        + max(handshake.anonce, handshake.snonce)
    )
    kck = _prf(pmk, b"Pairwise key expansion", data, 16)
    digest = hashlib.md5 if handshake.key_version == 1 else hashlib.sha1
    return hmac.new(kck, handshake.eapol_frame, digest).digest()[:16]


def passphrase_matches(handshake: Handshake, passphrase: str) -> bool:
    """Comprueba una frase de acceso WPA2-PSK contra el handshake, sin exponerla."""
    if not isinstance(passphrase, str) or not 8 <= len(passphrase) <= 63:
        return False
    pmk = pbkdf2_hmac("sha1", passphrase.encode("utf-8"), handshake.ssid.encode("utf-8"), 4096, 32)
    return hmac.compare_digest(pairwise_mic(pmk, handshake), handshake.mic)


class RecoveryProvider(Protocol):
    def matches(self, handshake: Handshake, passphrase: str) -> bool: ...


class Wpa2DictionaryProvider:
    """Proveedor real: PBKDF2 + PRF + MIC estándar de WPA2-PSK."""

    def matches(self, handshake: Handshake, passphrase: str) -> bool:
        return passphrase_matches(handshake, passphrase)


@dataclass(frozen=True)
class CredentialTestOutcome:
    status: str  # completed | failed | timedOut
    recovered: bool
    attempts: int
    entries_tested: int
    elapsed_ms: float
    secret_ref: str | None
    error_code: str | None


class CredentialTestService:
    """Ejecuta la prueba de diccionario y produce un resultado saneado."""

    def __init__(self, provider: RecoveryProvider | None = None,
                 clock=monotonic, timeout_seconds: int = MAX_CREDENTIAL_TEST_SECONDS):
        if not 1 <= timeout_seconds <= MAX_CREDENTIAL_TEST_SECONDS:
            raise CredentialTestError("El límite debe estar entre 1 y 600 segundos.")
        self.provider = provider or Wpa2DictionaryProvider()
        self.clock = clock
        self.timeout_seconds = timeout_seconds

    def run(self, handshake: Handshake, candidates: Iterable[str]) -> CredentialTestOutcome:
        if not isinstance(handshake, Handshake):
            raise CredentialTestError("Se requiere un handshake válido.")
        start = self.clock()
        attempts = 0
        try:
            for candidate in candidates:
                if self.clock() - start > self.timeout_seconds:
                    return self._finish("timedOut", False, attempts, attempts, start, None, None)
                attempts += 1
                if self.provider.matches(handshake, candidate):
                    return self._finish(
                        "completed", True, attempts, attempts, start,
                        sha256(candidate.encode("utf-8")).hexdigest(), None,
                    )
        except Exception:  # noqa: BLE001 — cualquier fallo del proveedor es un trabajo fallido saneado.
            return self._finish("failed", False, attempts, attempts, start, None, "recoveryProviderFailed")
        return self._finish("completed", False, attempts, attempts, start, None, None)

    def _finish(self, status, recovered, attempts, entries_tested, start, secret_ref, error_code):
        return CredentialTestOutcome(
            status=status, recovered=recovered, attempts=attempts,
            entries_tested=entries_tested,
            elapsed_ms=round((self.clock() - start) * 1000, 3),
            secret_ref=secret_ref, error_code=error_code,
        )
