"""Consulta permisos y guarda observaciones en la API local."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .discovery import AuthorizationError
from .models import AuthorizedNetwork, NetworkObservation, StoredNetworkBaseline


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
    for network in networks:
        if not network.passive_authorization_id:
            raise AuthorizationError("Cada radio requiere passiveAuthorizationId para un escaneo real.")
        _check_permission(network.passive_authorization_id, network.asset_id,
                          "passiveDiscovery", api_base,
                          "No se confirmó un permiso vigente de descubrimiento en la API local.")


def check_controlled_capture_permission(authorization_id: str, asset_id: str,
                                        api_base: str) -> dict:
    """Confirma en el backend el permiso controlledCapture justo antes del proveedor."""

    if not authorization_id:
        raise AuthorizationError("La captura controlada requiere authorizationId.")
    return _check_permission(
        authorization_id, asset_id, "controlledCapture", api_base,
        "No se confirmó un permiso vigente de captura controlada en la API local.",
    )


def check_controlled_credential_permission(authorization_id: str, asset_id: str,
                                           api_base: str) -> dict:
    """Confirma en el backend el permiso controlledCredentialTest antes de la prueba."""

    if not authorization_id:
        raise AuthorizationError("La prueba de credenciales requiere authorizationId.")
    return _check_permission(
        authorization_id, asset_id, "controlledCredentialTest", api_base,
        "No se confirmó un permiso vigente de prueba de credenciales en la API local.",
    )


def fetch_inventory_baselines(networks: list[AuthorizedNetwork], api_base: str) -> dict[str, StoredNetworkBaseline]:
    """Lee la última medición guardada; nunca deriva la línea base del escaneo actual."""

    opener, token = _api_client(api_base)
    baselines: dict[str, StoredNetworkBaseline] = {}
    for network in networks:
        request = Request(
            f"{api_base.rstrip('/')}/networks/{quote(network.asset_id, safe='')}",
            headers={"Authorization": f"Bearer {token}"},
        )
        try:
            with opener.open(request, timeout=5) as response:
                if response.status == 404:
                    continue
                if response.status != 200:
                    raise ValueError("La API rechazó la lectura del inventario.")
                record = json.load(response)
        except HTTPError as error:
            if error.code == 404:
                continue
            raise AuthorizationError("No se pudo consultar el inventario guardado.") from error
        except (URLError, OSError, ValueError) as error:
            raise AuthorizationError("No se pudo consultar el inventario guardado.") from error
        if (not isinstance(record, dict)
                or record.get("assetId") != network.asset_id
                or record.get("ssid") != network.ssid):
            raise AuthorizationError("El inventario guardado no corresponde al radio autorizado.")
        channel = record.get("channel")
        signal = record.get("signalPercent")
        if channel is not None and (not isinstance(channel, int) or not 1 <= channel <= 233):
            raise AuthorizationError("El inventario guardado contiene un canal inválido.")
        if signal is not None and (not isinstance(signal, int) or not 0 <= signal <= 100):
            raise AuthorizationError("El inventario guardado contiene una señal inválida.")
        baselines[network.asset_id] = StoredNetworkBaseline(
            asset_id=network.asset_id,
            ssid=network.ssid,
            security_protocol=record.get("securityProtocol"),
            cipher=record.get("cipher"),
            channel=channel,
            signal_percent=signal,
        )
    return baselines


def _check_permission(authorization_id: str, asset_id: str, scope: str,
                      api_base: str, error_message: str) -> dict:
    opener, token = _api_client(api_base)
    query = urlencode({"assetId": asset_id, "scope": scope})
    url = f"{api_base.rstrip('/')}/authorizations/{quote(authorization_id, safe='')}/validity?{query}"
    request = Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with opener.open(request, timeout=5) as response:
            if response.status != 200:
                raise ValueError("La API rechazó el permiso.")
            record = json.load(response)
    except (HTTPError, URLError, OSError, ValueError) as error:
        raise AuthorizationError(error_message) from error
    if (not isinstance(record, dict)
            or record.get("id") != authorization_id
            or record.get("assetId") != asset_id
            or record.get("scope") != scope
            or record.get("revokedAt") is not None):
        raise AuthorizationError("La API respondió con un permiso que no corresponde al radio y alcance.")
    return record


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


def submit_suspicious_alerts(alerts: list, api_base: str) -> list[dict]:
    """Entrega alertas saneadas; el backend revalida passiveDiscovery antes de persistir."""

    opener, token = _api_client(api_base)
    saved: list[dict] = []
    for alert in alerts:
        try:
            payload = alert.to_api_dict()
        except (AttributeError, ValueError) as error:
            raise SubmissionError("La alerta no tiene permiso o contrato válido.") from error
        request = Request(
            f"{api_base.rstrip('/')}/alerts",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with opener.open(request, timeout=10) as response:
                if response.status != 201:
                    raise ValueError("La API no confirmó la alerta.")
                record = json.load(response)
        except (HTTPError, URLError, OSError, ValueError) as error:
            raise SubmissionError(
                f"La API no guardó todas las alertas ({len(saved)} de {len(alerts)} confirmadas)."
            ) from error
        if (not isinstance(record, dict)
                or record.get("assetId") != payload["assetId"]
                or record.get("radioRef") != payload["radioRef"]
                or record.get("level") != payload["level"]
                or not record.get("createdAt")):
            raise SubmissionError("La API respondió con una alerta inesperada.")
        saved.append(record)
    return saved
