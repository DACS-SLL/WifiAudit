from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class RawNetwork:
    """Observación interna; el BSSID nunca se serializa como salida pública."""

    ssid: str
    bssid: str
    wifi_standard: str | None
    security_protocol: str | None
    authentication: str | None
    cipher: str | None
    channel: int | None
    signal_percent: int | None


@dataclass(frozen=True)
class AuthorizedNetwork:
    """Mapeo local entre un radio autorizado y su identificador opaco."""

    asset_id: str
    ssid: str
    bssid: str
    passive_authorization_id: str | None = None


@dataclass(frozen=True)
class StoredNetworkBaseline:
    """Última medición persistida que sirve de línea base, no el escaneo actual."""

    asset_id: str
    ssid: str
    security_protocol: str | None
    cipher: str | None
    channel: int | None
    signal_percent: int | None


@dataclass(frozen=True)
class NetworkObservation:
    asset_id: str
    ssid: str
    wifi_standard: str | None
    security_protocol: str | None
    authentication: str | None
    cipher: str | None
    channel: int | None
    signal_percent: int | None
    signal_dbm: float | None
    observed_at: str
    source: str = "detected"
    passive_authorization_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "assetId": self.asset_id,
            "ssid": self.ssid,
            "wifiStandard": self.wifi_standard,
            "securityProtocol": self.security_protocol,
            "authentication": self.authentication,
            "cipher": self.cipher,
            "channel": self.channel,
            "signalPercent": self.signal_percent,
            "signalDbm": self.signal_dbm,
            "observedAt": self.observed_at,
            "source": self.source,
            "note": "",
        }
        if self.passive_authorization_id is not None:
            payload["passiveAuthorizationId"] = self.passive_authorization_id
        return payload


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
