from __future__ import annotations

import json
import re
from pathlib import Path

from .models import AuthorizedNetwork, NetworkObservation, RawNetwork, utc_now


class AuthorizationError(ValueError):
    pass


def _normalize_bssid(value: str) -> str:
    compact = re.sub(r"[^0-9a-fA-F]", "", value).lower()
    if len(compact) != 12:
        raise AuthorizationError("Cada BSSID autorizado debe contener 12 dígitos hexadecimales.")
    return ":".join(compact[index : index + 2] for index in range(0, 12, 2))


def load_authorization(path: str | Path) -> list[AuthorizedNetwork]:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise AuthorizationError("No se pudo leer el registro local de autorización.") from error

    if payload.get("scope") != "passiveDiscovery":
        raise AuthorizationError("La autorización debe tener alcance passiveDiscovery.")
    if payload.get("confirmed") is not True:
        raise AuthorizationError("La autorización debe confirmar explícitamente el descubrimiento pasivo.")
    entries = payload.get("authorizedNetworks")
    if not isinstance(entries, list) or not entries:
        raise AuthorizationError("La autorización debe incluir al menos una red.")

    authorized: list[AuthorizedNetwork] = []
    seen_ids: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise AuthorizationError("Cada red autorizada debe ser un objeto.")
        asset_id = str(entry.get("assetId", "")).strip()
        ssid = str(entry.get("ssid", "")).strip()
        bssid = _normalize_bssid(str(entry.get("bssid", "")))
        if not asset_id or len(asset_id) > 80 or not ssid or len(ssid) > 120:
            raise AuthorizationError("assetId y ssid son obligatorios y deben respetar sus límites.")
        if asset_id in seen_ids:
            raise AuthorizationError("Cada assetId autorizado debe ser único.")
        seen_ids.add(asset_id)
        authorized.append(AuthorizedNetwork(asset_id=asset_id, ssid=ssid, bssid=bssid))
    return authorized


def discover_authorized_networks(
    raw_networks: list[RawNetwork],
    authorized_networks: list[AuthorizedNetwork],
    observed_at: str | None = None,
) -> list[NetworkObservation]:
    """Filtra antes de serializar para no exponer redes ajenas al alcance."""

    authorization = {(item.ssid, item.bssid): item for item in authorized_networks}
    timestamp = observed_at or utc_now()
    observations: list[NetworkObservation] = []
    for raw in raw_networks:
        allowed = authorization.get((raw.ssid, raw.bssid))
        if allowed is None:
            continue
        observations.append(
            NetworkObservation(
                asset_id=allowed.asset_id,
                ssid=raw.ssid,
                wifi_standard=raw.wifi_standard,
                security_protocol=raw.security_protocol,
                authentication=raw.authentication,
                cipher=raw.cipher,
                channel=raw.channel,
                signal_percent=raw.signal_percent,
                signal_dbm=None,
                observed_at=timestamp,
            )
        )
    return observations
