"""Comprueba en la API local permisos vigentes antes de consultar el adaptador."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .discovery import AuthorizationError
from .models import AuthorizedNetwork


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def check_live_permissions(networks: list[AuthorizedNetwork], api_base: str) -> None:
    parsed = urlsplit(api_base)
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.path.rstrip("/") != "/api/v1"):
        raise AuthorizationError("La API de permisos debe ser la API local /api/v1 en loopback.")
    token = os.getenv("WIFIAUDIT_API_TOKEN", "")
    if len(token) < 32:
        raise AuthorizationError("Configura WIFIAUDIT_API_TOKEN para consultar permisos antes del escaneo.")
    opener = build_opener(ProxyHandler({}), _NoRedirect())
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
        if (record.get("id") != network.passive_authorization_id
                or record.get("assetId") != network.asset_id
                or record.get("scope") != "passiveDiscovery"
                or record.get("revokedAt") is not None):
            raise AuthorizationError("La API respondió con un permiso que no corresponde al radio.")
