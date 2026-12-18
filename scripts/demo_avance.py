"""Versión candidata de avance: API e interfaz locales con datos sintéticos temporales."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import uvicorn
from fastapi.testclient import TestClient

from backend.app import create_app
from scripts.serve_frontend import HOST, PORT, Handler, ThreadingHTTPServer


def seed(app, token: str) -> None:
    """Crea solo observaciones, auditorías y alertas ficticias para la exposición."""
    now = datetime.now(timezone.utc).isoformat()
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
        for number, (protocol, score, level) in enumerate(
            (("WPA2", 40, "review"), ("WPA3", 75, "suspicious")), start=1
        ):
            asset = f"lab-avance-{number:02d}"
            network = client.post("/api/v1/networks", json={
                "assetId": asset, "ssid": f"Laboratorio sintético {number}",
                "wifiStandard": "802.11ax", "securityProtocol": protocol,
                "cipher": "CCMP", "authentication": "PSK",
                "channel": 6 if number == 1 else 36,
                "signalPercent": 74 if number == 1 else 61,
                "source": "synthetic", "observedAt": now,
            })
            network.raise_for_status()
            assessment = client.post("/api/v1/authorizations", json={
                "assetId": asset, "actorName": "Operador de demostración",
                "confirmed": True, "scope": "configurationAssessment",
                "validForMinutes": 60,
                "reason": "Evaluación de configuración del radio del laboratorio.",
            })
            assessment.raise_for_status()
            audit = client.post("/api/v1/audits", json={
                "assetId": asset, "authorizationId": assessment.json()["id"],
                "operation": "configurationAssessment",
            })
            audit.raise_for_status()
            discovery = client.post("/api/v1/authorizations", json={
                "assetId": asset, "actorName": "Operador de demostración",
                "confirmed": True, "scope": "passiveDiscovery",
                "validForMinutes": 60,
                "reason": "Descubrimiento pasivo para la vigilancia de alertas.",
            })
            discovery.raise_for_status()
            alert = client.post("/api/v1/alerts", json={
                "assetId": asset, "passiveAuthorizationId": discovery.json()["id"],
                "observedAt": now, "level": level, "score": score,
                "radioRef": f"radio-{number:012x}",
                "indicators": (["unknownRadioForAuthorizedSsid"] if number == 1 else
                               ["unknownRadioForAuthorizedSsid", "securityDowngrade"]),
                "explanation": "Indicio sintético para revisar en la demostración.",
                "limitations": ["No demuestra suplantación ni proviene de una captura real."],
            })
            alert.raise_for_status()

        dictionary = client.post(
            "/api/v1/dictionaries?name=corpus-demostracion",
            content="clave-demo-uno\nclave-demo-dos\nclave-demo-tres\n".encode("utf-8"),
            headers={"Content-Type": "text/plain; charset=utf-8"},
        )
        dictionary.raise_for_status()
        test_permit = client.post("/api/v1/authorizations", json={
            "assetId": "lab-avance-01", "actorName": "Operador de demostración",
            "confirmed": True, "scope": "controlledCredentialTest", "validForMinutes": 60,
            "reason": "Prueba controlada de credenciales de demostración.",
        })
        test_permit.raise_for_status()
        client.post("/api/v1/jobs", json={
            "assetId": "lab-avance-01", "authorizationId": test_permit.json()["id"],
            "dictionaryId": dictionary.json()["id"], "captureReferenceId": "captura-demo-0001",
            "operation": "controlledCredentialTest",
            "result": {"status": "completed", "recovered": False, "attempts": 3,
                       "entriesTested": 3, "elapsedMs": 1875.0, "secretRef": None, "errorCode": None},
        }).raise_for_status()


def check_demo() -> None:
    base = f"http://{HOST}:{PORT}"
    with urlopen(base + "/", timeout=5) as response:
        assert response.status == 200
        page = response.read()
        assert b"WifiAudit" in page or b"WiFiAudit" in page
    for endpoint in ("networks", "audits", "alerts"):
        with urlopen(base + "/api/v1/" + endpoint, timeout=5) as response:
            data = json.load(response)
            assert response.status == 200 and len(data["items"]) == 2
    try:
        urlopen(f"http://{HOST}:8000/api/v1/networks", timeout=5)
    except HTTPError as error:
        assert error.code == 401
    else:
        raise AssertionError("La API directa respondió sin token.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inicia la build local de avance de WifiAudit.")
    parser.add_argument("--check", action="store_true", help="Verifica el recorrido HTTP y termina")
    args = parser.parse_args(argv)
    token = secrets.token_urlsafe(32)
    os.environ["WIFIAUDIT_API_TOKEN"] = token
    with tempfile.TemporaryDirectory(prefix="wifiaudit-avance-") as directory:
        app = create_app(db_path=Path(directory) / "avance.db", token=token)
        seed(app, token)
        proxy = ThreadingHTTPServer((HOST, PORT), Handler)
        backend = uvicorn.Server(uvicorn.Config(app, host=HOST, port=8000, log_level="error"))
        backend_thread = Thread(target=backend.run, daemon=True)
        proxy_thread = Thread(target=proxy.serve_forever, daemon=True)
        try:
            backend_thread.start()
            proxy_thread.start()
            for _ in range(50):
                try:
                    with urlopen(f"http://{HOST}:8000/health", timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("La API local no inició; comprueba que el puerto 8000 esté libre.")
            check_demo()
            print("Build de avance lista: http://127.0.0.1:8765", flush=True)
            print("Dos radios, auditorías y alertas SINTÉTICOS; sin captura WiFi real.", flush=True)
            if args.check:
                print("OK: interfaz, inventario, auditorías, alertas y rechazo 401 sin token.")
            else:
                print("Presiona Ctrl+C para cerrar y borrar la base temporal.", flush=True)
                while True:
                    time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            proxy.shutdown()
            proxy.server_close()
            backend.should_exit = True
            backend_thread.join(timeout=5)
            proxy_thread.join(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
