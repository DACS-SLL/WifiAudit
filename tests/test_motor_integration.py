"""Recorrido sintético del motor al backend sin consultar hardware ni abrir puertos."""

import io
import json
from contextlib import redirect_stdout
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import create_app
from motor_wifi.cli import main


TOKEN = "test-token-with-at-least-32-characters"
NETSH_SAMPLE = """SSID 1 : LABORATORIO-DEMO
    Autenticación : WPA3-Personal
    Cifrado : CCMP
    BSSID 1 : 02:11:22:33:44:55
         Señal : 74%
         Tipo de radio : 802.11ax
         Canal : 36
SSID 2 : LABORATORIO-DEMO
    Autenticación : Abierta
    BSSID 1 : 02:aa:bb:cc:dd:ee
         Señal : 95%
         Tipo de radio : 802.11n
         Canal : 6
"""


class LocalOpener:
    def __init__(self, client):
        self.client = client

    def open(self, request, timeout):
        response = self.client.request(
            request.get_method(), request.full_url,
            headers=dict(request.header_items()), content=request.data,
        )
        payload = io.BytesIO(response.content)
        payload.status = response.status_code
        return payload


def test_live_flow_preflights_and_saves_authorized_radio(tmp_path):
    app = create_app(tmp_path / "test.db", TOKEN)
    with TestClient(app, headers={"Authorization": f"Bearer {TOKEN}"}) as client:
        baseline = client.post("/api/v1/networks", json={
            "assetId": "lab-radio-01", "ssid": "LABORATORIO-DEMO",
            "wifiStandard": "802.11ax", "securityProtocol": "WPA3",
            "authentication": "SAE", "cipher": "CCMP", "channel": 36,
            "signalPercent": 74, "signalDbm": None,
            "observedAt": datetime.now(timezone.utc).isoformat(), "source": "synthetic",
        })
        assert baseline.status_code == 201
        permission = client.post("/api/v1/authorizations", json={
            "assetId": "lab-radio-01", "confirmed": True,
            "actorName": "Operador sintético", "scope": "passiveDiscovery",
        })
        assert permission.status_code == 201
        registry = tmp_path / "authorization.json"
        registry.write_text(json.dumps({
            "confirmed": True, "scope": "passiveDiscovery",
            "authorizedNetworks": [{
                "assetId": "lab-radio-01", "ssid": "LABORATORIO-DEMO",
                "bssid": "02:11:22:33:44:55",
                "passiveAuthorizationId": permission.json()["id"],
            }],
        }), encoding="utf-8")
        output = io.StringIO()
        with patch.dict("os.environ", {
                    "WIFIAUDIT_API_TOKEN": TOKEN,
                    "WIFIAUDIT_ALERT_SALT": "test-only-alert-salt-1234",
                }), \
                patch("motor_wifi.permissions.build_opener", return_value=LocalOpener(client)), \
                patch("motor_wifi.cli.run_netsh_scan", return_value=NETSH_SAMPLE), \
                redirect_stdout(output):
            assert main(["--authorization", str(registry), "--scanner", "netsh"]) == 0
        saved = json.loads(output.getvalue())
        assert len(saved) == 1
        assert saved[0]["assetId"] == "lab-radio-01"
        assert saved[0]["source"] == "detected"
        assert saved[0]["createdAt"]
        assert "02:aa:bb:cc:dd:ee" not in output.getvalue()
        assert "passiveAuthorizationId" not in output.getvalue()
        inventory = client.get("/api/v1/networks").json()
        assert len(inventory["items"]) == 1
        alerts = client.get("/api/v1/alerts").json()["items"]
        assert len(alerts) == 1 and alerts[0]["level"] == "suspicious"
        assert "02:aa:bb:cc:dd:ee" not in json.dumps(alerts)


def test_live_flow_legitimate_scan_and_authorized_mesh_produce_no_alerts(tmp_path):
    legit_scan = """SSID 1 : LABORATORIO-DEMO
    Autenticación : WPA3-Personal
    Cifrado : CCMP
    BSSID 1 : 02:11:22:33:44:55
         Señal : 76%
         Tipo de radio : 802.11ax
         Canal : 36
SSID 2 : LABORATORIO-DEMO
    Autenticación : WPA3-Personal
    Cifrado : CCMP
    BSSID 1 : 02:11:22:33:44:66
         Señal : 72%
         Tipo de radio : 802.11ax
         Canal : 36
"""
    app = create_app(tmp_path / "test.db", TOKEN)
    with TestClient(app, headers={"Authorization": f"Bearer {TOKEN}"}) as client:
        for asset_id in ("lab-radio-01", "lab-radio-02"):
            assert client.post("/api/v1/networks", json={
                "assetId": asset_id, "ssid": "LABORATORIO-DEMO",
                "wifiStandard": "802.11ax", "securityProtocol": "WPA3",
                "authentication": "SAE", "cipher": "CCMP", "channel": 36,
                "signalPercent": 74, "signalDbm": None,
                "observedAt": datetime.now(timezone.utc).isoformat(), "source": "synthetic",
            }).status_code == 201
        permissions = []
        for asset_id in ("lab-radio-01", "lab-radio-02"):
            resp = client.post("/api/v1/authorizations", json={
                "assetId": asset_id, "confirmed": True,
                "actorName": "Operador sintético", "scope": "passiveDiscovery",
            })
            assert resp.status_code == 201
            permissions.append(resp.json()["id"])
        registry = tmp_path / "authorization.json"
        registry.write_text(json.dumps({
            "confirmed": True, "scope": "passiveDiscovery",
            "authorizedNetworks": [
                {
                    "assetId": "lab-radio-01", "ssid": "LABORATORIO-DEMO",
                    "bssid": "02:11:22:33:44:55",
                    "passiveAuthorizationId": permissions[0],
                },
                {
                    "assetId": "lab-radio-02", "ssid": "LABORATORIO-DEMO",
                    "bssid": "02:11:22:33:44:66",
                    "passiveAuthorizationId": permissions[1],
                },
            ],
        }), encoding="utf-8")
        output = io.StringIO()
        with patch.dict("os.environ", {
                    "WIFIAUDIT_API_TOKEN": TOKEN,
                    "WIFIAUDIT_ALERT_SALT": "test-only-alert-salt-1234",
                }), \
                patch("motor_wifi.permissions.build_opener", return_value=LocalOpener(client)), \
                patch("motor_wifi.cli.run_netsh_scan", return_value=legit_scan), \
                redirect_stdout(output):
            assert main(["--authorization", str(registry), "--scanner", "netsh"]) == 0
        saved = json.loads(output.getvalue())
        assert [item["assetId"] for item in saved] == ["lab-radio-01", "lab-radio-02"]
        assert client.get("/api/v1/alerts").json()["items"] == []
