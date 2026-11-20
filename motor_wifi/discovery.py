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
        # utf-8-sig acepta tanto UTF-8 normal como el BOM que Windows PowerShell
        # puede añadir con `Set-Content -Encoding utf8`.
        payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise AuthorizationError("No se pudo leer el registro local de autorización.") from error

    if not isinstance(payload, dict):
        raise AuthorizationError("El registro de autorización debe ser un objeto JSON.")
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
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", asset_id) or not ssid or len(ssid) > 120:
            raise AuthorizationError("assetId y ssid son obligatorios y deben respetar sus límites.")
        permission_id = entry.get("passiveAuthorizationId")
        if permission_id is not None and (not isinstance(permission_id, str) or not permission_id.strip()):
            raise AuthorizationError("passiveAuthorizationId debe ser un identificador no vacío.")
        if asset_id in seen_ids:
            raise AuthorizationError("Cada assetId autorizado debe ser único.")
        seen_ids.add(asset_id)
        authorized.append(AuthorizedNetwork(asset_id=asset_id, ssid=ssid, bssid=bssid,
                                            passive_authorization_id=permission_id))
    return authorized


def discover_authorized_networks(
    raw_networks: list[RawNetwork],
    authorized_networks: list[AuthorizedNetwork],
    observed_at: str | None = None,
    *,
    source: str,
) -> list[NetworkObservation]:
    """Filtra antes de serializar para no exponer redes ajenas al alcance."""

    if source not in {"synthetic", "detected"}:
        raise ValueError("El origen debe ser synthetic o detected.")
    if source == "detected" and any(not item.passive_authorization_id for item in authorized_networks):
        raise AuthorizationError("Una observación detected requiere passiveAuthorizationId.")

    authorization = {(item.ssid, item.bssid): item for item in authorized_networks}
    timestamp = observed_at or utc_now()
    observations: list[NetworkObservation] = []
    seen: set[str] = set()
    for raw in raw_networks:
        allowed = authorization.get((raw.ssid, raw.bssid))
        if allowed is None:
            continue
        if allowed.asset_id in seen:
            continue
        seen.add(allowed.asset_id)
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
                source=source,
                passive_authorization_id=allowed.passive_authorization_id if source == "detected" else None,
            )
        )
    return observations
