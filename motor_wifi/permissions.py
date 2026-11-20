"""Consulta permisos y guarda observaciones en la API local."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .discovery import AuthorizationError
from .models import AuthorizedNetwork, NetworkObservation


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class SubmissionError(RuntimeError):
    pass


def _api_client(api_base: str):
    parsed = urlsplit(api_base)
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.path.rstrip("/") != "/api/v1"):
        raise AuthorizationError("La API de permisos debe ser la API local /api/v1 en loopback.")
    token = os.getenv("WIFIAUDIT_API_TOKEN", "")
    if len(token) < 32:
        raise AuthorizationError("Configura WIFIAUDIT_API_TOKEN para consultar permisos antes del escaneo.")
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    return opener, token


def check_live_permissions(networks: list[AuthorizedNetwork], api_base: str) -> None:
    opener, token = _api_client(api_base)
    for network in networks:
        if not network.passive_authorization_id:
            raise AuthorizationError("Cada radio requiere passiveAuthorizationId para un escaneo real.")
        query = urlencode({"assetId": network.asset_id, "scope": "passiveDiscovery"})
        url = f"{api_base.rstrip('/')}/authorizations/{quote(network.passive_authorization_id, safe='')}/validity?{query}"
        request = Request(url, headers={"Authorization": f"Bearer {token}"})
        try:
            with opener.open(request, timeout=5) as response:
                record = json.load(response)
        except (HTTPError, URLError, OSError, ValueError) as error:
            raise AuthorizationError("No se confirmó un permiso vigente de descubrimiento en la API local.") from error
        if (not isinstance(record, dict)
                or record.get("id") != network.passive_authorization_id
                or record.get("assetId") != network.asset_id
                or record.get("scope") != "passiveDiscovery"
                or record.get("revokedAt") is not None):
            raise AuthorizationError("La API respondió con un permiso que no corresponde al radio.")


def submit_observations(observations: list[NetworkObservation], api_base: str) -> list[dict]:
    """Guarda solo lecturas reales; el backend revalida el permiso de cada una."""
    opener, token = _api_client(api_base)
    saved: list[dict] = []
    for observation in observations:
        if observation.source != "detected" or not observation.passive_authorization_id:
            raise SubmissionError("Solo se envían lecturas detectadas con permiso identificado.")
        request = Request(
            f"{api_base.rstrip('/')}/networks",
            data=json.dumps(observation.to_dict(), ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with opener.open(request, timeout=10) as response:
                if response.status != 201:
                    raise ValueError("La API no confirmó el guardado.")
                record = json.load(response)
        except (HTTPError, URLError, OSError, ValueError) as error:
            status = f" HTTP {error.code}." if isinstance(error, HTTPError) else ""
            raise SubmissionError(
                f"La API no guardó todas las observaciones ({len(saved)} de {len(observations)} confirmadas);"
                f" no reintentes sin revisar el historial.{status}"
            ) from error
        if (not isinstance(record, dict)
                or record.get("assetId") != observation.asset_id
                or record.get("ssid") != observation.ssid
                or record.get("source") != "detected"
                or not record.get("createdAt")):
            raise SubmissionError("La API respondió con un registro inesperado; revisa el historial.")
        public_fields = (
            "assetId", "ssid", "channel", "signalPercent", "signalDbm",
            "wifiStandard", "securityProtocol", "cipher", "authentication",
            "observedAt", "createdAt", "source", "note",
        )
        saved.append({field: record.get(field) for field in public_fields})
    return saved
