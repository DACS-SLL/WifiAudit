"""Indicadores explicables de AP sospechoso; no determina suplantación."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
import re


AlertLevel = Literal["none", "review", "suspicious"]


@dataclass(frozen=True)
class AccessPointBaseline:
    ssid_alias: str
    authorized_bssids: frozenset[str]
    security_protocol: str | None
    cipher: str | None
    expected_channels: frozenset[int]
    typical_signal_percent: int | None = None

    def __post_init__(self):
        if not self.ssid_alias or not self.authorized_bssids:
            raise ValueError("La línea base requiere SSID y al menos un radio autorizado.")
        for bssid in self.authorized_bssids:
            validate_bssid(bssid)
        validate_channel_set(self.expected_channels)
        validate_signal(self.typical_signal_percent)


@dataclass(frozen=True)
class AccessPointObservation:
    ssid_alias: str
    bssid: str
    security_protocol: str | None
    cipher: str | None
    channel: int | None
    signal_percent: int | None

    def __post_init__(self):
        if not self.ssid_alias:
            raise ValueError("La observación requiere un alias SSID.")
        validate_bssid(self.bssid)
        validate_channel_set(frozenset() if self.channel is None else frozenset({self.channel}))
        validate_signal(self.signal_percent)


@dataclass(frozen=True)
class SuspiciousApResult:
    level: AlertLevel
    score: int
    radio_ref: str
    indicators: tuple[str, ...]
    explanation: str
    limitations: tuple[str, ...]

    def to_dict(self):
        return {
            "level": self.level,
            "score": self.score,
            "radioRef": self.radio_ref,
            "indicators": list(self.indicators),
            "explanation": self.explanation,
            "limitations": list(self.limitations),
        }


def normalize(value):
    return str(value or "").strip().upper()


def validate_bssid(value: str):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", value):
        raise ValueError("El BSSID debe tener formato hexadecimal normalizado.")


def validate_channel_set(channels: frozenset[int]):
    if any(not isinstance(channel, int) or not 1 <= channel <= 233 for channel in channels):
        raise ValueError("Los canales deben estar entre 1 y 233.")


def validate_signal(value: int | None):
    if value is not None and (not isinstance(value, int) or not 0 <= value <= 100):
        raise ValueError("La señal porcentual debe estar entre 0 y 100.")


def opaque_radio_ref(bssid: str, salt: str) -> str:
    if not isinstance(salt, str) or len(salt) < 16:
        raise ValueError("La sal local debe contener al menos 16 caracteres.")
    return "radio-" + sha256(f"{salt}:{bssid.lower()}".encode("utf-8")).hexdigest()[:12]


def evaluate_suspicious_ap(
    baseline: AccessPointBaseline,
    observation: AccessPointObservation,
    *,
    local_salt: str,
) -> SuspiciousApResult:
    if observation.ssid_alias != baseline.ssid_alias:
        return SuspiciousApResult(
            "none", 0, opaque_radio_ref(observation.bssid, local_salt), (),
            "La observación no anuncia el SSID del activo comparado.",
            ("No se evaluaron tramas ni identidad criptográfica del punto de acceso.",),
        )

    score = 0
    indicators: list[str] = []
    normalized_bssid = observation.bssid.lower()
    if normalized_bssid not in {item.lower() for item in baseline.authorized_bssids}:
        score += 40
        indicators.append("unknownRadioForAuthorizedSsid")

    baseline_security = normalize(baseline.security_protocol)
    observed_security = normalize(observation.security_protocol)
    security_rank = {"OPEN": 0, "WEP": 1, "WPA": 2, "WPA2": 3, "WPA3": 4}
    if baseline_security in security_rank and observed_security in security_rank:
        if security_rank[observed_security] < security_rank[baseline_security]:
            score += 35
            indicators.append("securityDowngrade")
    elif baseline_security and observed_security != baseline_security:
        score += 15
        indicators.append("securityMismatch")

    if normalize(baseline.cipher) and normalize(observation.cipher) != normalize(baseline.cipher):
        score += 20
        indicators.append("cipherMismatch")

    if observation.channel is not None and baseline.expected_channels:
        if observation.channel not in baseline.expected_channels:
            score += 10
            indicators.append("unexpectedChannel")

    if (baseline.typical_signal_percent is not None and observation.signal_percent is not None
            and abs(observation.signal_percent - baseline.typical_signal_percent) >= 35):
        score += 10
        indicators.append("abruptSignalChange")

    if score >= 60:
        level: AlertLevel = "suspicious"
        explanation = "Coinciden varios indicios que requieren verificación humana inmediata."
    elif score >= 30:
        level = "review"
        explanation = "Existe un indicio aislado o ambiguo que debe contrastarse con el inventario."
    else:
        level = "none"
        explanation = "No se alcanzó el umbral de alerta con los metadatos disponibles."

    limitations = (
        "Compartir SSID no demuestra suplantación ni identidad del punto de acceso.",
        "Mallas, extensores, reemplazos y cambios de canal pueden producir falsos positivos.",
        "La señal porcentual depende del adaptador, posición e instante de medición.",
        "Se requiere inventario autorizado y evidencia adicional antes de atribuir intención.",
    )
    return SuspiciousApResult(
        level, min(score, 100), opaque_radio_ref(observation.bssid, local_salt),
        tuple(indicators), explanation, limitations,
    )
