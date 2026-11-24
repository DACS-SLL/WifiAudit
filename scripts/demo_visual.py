"""Demo local temporal con observaciones sintéticas, sin acceso a la red Wi-Fi."""
import os
import secrets
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from threading import Thread
from urllib.request import urlopen

import uvicorn
from fastapi.testclient import TestClient

from backend.app import create_app
from scripts.serve_frontend import Handler, HOST, PORT, ThreadingHTTPServer


def main():
    token = secrets.token_urlsafe(32)
    os.environ["WIFIAUDIT_API_TOKEN"] = token
    with tempfile.TemporaryDirectory(prefix="wifiaudit-visual-") as temporary:
        app = create_app(db_path=Path(temporary) / "demo.db", token=token)
        with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
            network = client.post("/api/v1/networks", json={
                "assetId": "lab-sintetico-01", "ssid": "Laboratorio sintético",
                "securityProtocol": "WPA2", "cipher": "CCMP", "authentication": "PSK",
                "wifiStandard": "802.11ax", "channel": 6, "signalPercent": 74,
                "source": "synthetic", "observedAt": datetime.now(timezone.utc).isoformat(),
            })
            network.raise_for_status()
            permission = client.post("/api/v1/authorizations", json={
                "assetId": "lab-sintetico-01", "confirmed": True,
                "actorName": "Operador de demostración", "scope": "configurationAssessment",
                "validForMinutes": 60,
            })
            permission.raise_for_status()
            audit = client.post("/api/v1/audits", json={
                "assetId": "lab-sintetico-01", "authorizationId": permission.json()["id"],
                "operation": "configurationAssessment",
            })
            audit.raise_for_status()
        backend = uvicorn.Server(uvicorn.Config(app, host=HOST, port=8000, log_level="warning"))
        thread = Thread(target=backend.run, daemon=True)
        thread.start()
        for _ in range(50):
            try:
                urlopen(f"http://{HOST}:8000/health", timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError("El backend no inició")
        server = ThreadingHTTPServer((HOST, PORT), Handler)
        print(f"Demo sintética con API local: http://{HOST}:{PORT}", flush=True)
        try:
            server.serve_forever()
        finally:
            server.server_close()
            backend.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
