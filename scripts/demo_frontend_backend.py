"""Comprueba el recorrido HTTP local sin equipo WiFi ni datos reales."""

from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import os
import secrets
import time

import uvicorn

from backend.app import create_app
from scripts.serve_frontend import Handler, HOST, PORT, ThreadingHTTPServer


def call(path, body=None, origin=None):
    headers = {"Content-Type": "application/json"}
    if origin:
        headers["Origin"] = origin
    request = Request(
        f"http://{HOST}:{PORT}/api/v1{path}",
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers=headers,
    )
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error) if error.headers.get_content_type() == "application/json" else {}


def main():
    token = secrets.token_urlsafe(32)
    os.environ["WIFIAUDIT_API_TOKEN"] = token
    with TemporaryDirectory() as temporary:
        app = create_app(db_path=Path(temporary) / "demo.db", token=token)
        backend = uvicorn.Server(uvicorn.Config(app, host=HOST, port=8000, log_level="critical"))
        backend_thread = Thread(target=backend.run, daemon=True)
        backend_thread.start()
        proxy = ThreadingHTTPServer((HOST, PORT), Handler)
        proxy_thread = Thread(target=proxy.serve_forever, daemon=True)
        proxy_thread.start()
        try:
            for _ in range(50):
                try:
                    urlopen(f"http://{HOST}:8000/health", timeout=1).read()
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise AssertionError("El backend no inició.")
            status, empty = call("/networks?limit=100&offset=0")
            assert status == 200 and empty["items"] == []
            observation = {
                "assetId": "lab-01", "ssid": "Red sintética", "wifiStandard": "802.11ax",
                "securityProtocol": "WPA2", "authentication": "PSK", "cipher": "CCMP",
                "channel": 6, "signalPercent": 74, "signalDbm": None,
                "observedAt": datetime.now(timezone.utc).isoformat(), "source": "synthetic", "note": "",
            }
            status, network = call("/networks", observation)
            assert status == 201 and network["assetId"] == "lab-01"
            status, denied = call("/audits", {
                "assetId": "lab-01", "authorizationId": "ninguno", "operation": "configurationAssessment"
            })
            assert status == 403 and denied["error"]["code"] == "authorization_invalid"
            status, permission = call("/authorizations", {
                "assetId": "lab-01", "actorName": "Operador", "confirmed": True,
                "scope": "configurationAssessment", "validForMinutes": 60,
            })
            assert status == 201
            status, audit = call("/audits", {
                "assetId": "lab-01", "authorizationId": permission["id"],
                "operation": "configurationAssessment",
            })
            assert status == 201 and audit["result"]["level"] == "review"
            status, history = call("/audits?limit=100&offset=0")
            assert status == 200 and history["items"][0]["id"] == audit["id"]
            status, _ = call("/authorizations", {
                "assetId": "lab-01", "actorName": "Operador", "confirmed": True,
                "scope": "configurationAssessment", "validForMinutes": 60,
            }, origin="http://evil.example")
            assert status == 403
            try:
                urlopen(f"http://{HOST}:8000/api/v1/networks", timeout=5)
                raise AssertionError("La API directa aceptó una petición sin token.")
            except HTTPError as error:
                assert error.code == 401
            print("OK: proxy y backend, inventario, permiso, 403, auditoría, historial y origen rechazado.")
        finally:
            proxy.shutdown()
            proxy.server_close()
            backend.should_exit = True
            backend_thread.join(timeout=5)


if __name__ == "__main__":
    main()
