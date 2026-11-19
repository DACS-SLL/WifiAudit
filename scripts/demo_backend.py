"""Recorrido HTTP en memoria con SQLite temporal; no abre servidor ni opera redes."""

import argparse
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from backend.app import create_app


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Guardar la evidencia JSON sintética")
    options = parser.parse_args()
    token = secrets.token_urlsafe(32)
    with TemporaryDirectory() as temporary:
        path = Path(temporary) / "demo.db"
        headers = {"Authorization": f"Bearer {token}"}
        with TestClient(create_app(path, token), headers=headers) as client:
            network_response = client.post("/api/v1/networks", json={
                "assetId": "lab-radio-demo", "ssid": "Laboratorio sintético DC3",
                "wifiStandard": "802.11ax", "securityProtocol": "WPA2", "cipher": "CCMP",
                "authentication": "PSK", "channel": 6, "signalPercent": 74,
                "signalDbm": None, "observedAt": datetime.now(timezone.utc).isoformat(), "source": "synthetic",
            })
            assert network_response.status_code == 201
            network = network_response.json()
            rejected = client.post("/api/v1/audits", json={
                "assetId": network["assetId"], "authorizationId": "inexistente",
            })
            assert rejected.status_code == 403
            auth_response = client.post("/api/v1/authorizations", json={
                "assetId": network["assetId"], "scope": "configurationAssessment",
                "confirmed": True, "actorName": "Operador de demostración",
            })
            assert auth_response.status_code == 201
            auth = auth_response.json()
            response = client.post("/api/v1/audits", json={
                "assetId": network["assetId"], "authorizationId": auth["id"],
            })
            assert response.status_code == 201
            audit = response.json()
        with TestClient(create_app(path, token), headers=headers) as restarted:
            restored = restarted.get(f"/api/v1/audits/{audit['id']}").json()
            assert restored == audit
        evidence = {
            "dataType": "synthetic", "network": network,
            "rejectedWithoutPermission": {"status": rejected.status_code, "body": rejected.json()},
            "authorization": auth, "audit": audit, "sameResultAfterRestart": restored == audit,
        }
        content = json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
        if options.output:
            options.output.parent.mkdir(parents=True, exist_ok=True)
            options.output.write_text(content, encoding="utf-8")
        print(content)


if __name__ == "__main__":
    run()
