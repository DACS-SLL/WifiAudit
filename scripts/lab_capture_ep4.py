"""Ejecutor presencial de EP4 para un radio y un cliente propios o autorizados.

Arranca una API temporal en loopback, registra observación y permiso de esta sesión,
ejecuta el proveedor real y elimina la base y captura privadas al salir.
No configura el adaptador ni provoca reconexiones del cliente.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from unittest.mock import patch

from motor_wifi.controlled_capture import (
    BackendCapturePermissionValidator,
    CaptureRequest,
    ControlledCaptureService,
    DumpcapEapolProvider,
    PrivateEvidenceStore,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
MAC = re.compile(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\Z")
ASSET = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\Z")
INTERFACE = re.compile(r"[A-Za-z0-9._-]{1,40}\Z")


class LabError(RuntimeError):
    """Error legible sin revelar identificadores privados."""


def radio_info(interface: str, channel: int, mode: str = "monitor") -> None:
    """Falla antes de capturar si la interfaz no está lista para el modo elegido.

    `monitor`: la interfaz observa 802.11 en el canal del router (opción A, cliente
    aparte). `managed`: la propia PC es el cliente conectado al router y EAPOL llega
    con trama Ethernet (opción B). Cada modo exige el tipo de enlace adecuado.
    """
    if mode not in ("monitor", "managed"):
        raise LabError("El modo debe ser monitor o managed.")
    if not INTERFACE.fullmatch(interface):
        raise LabError("El nombre de la interfaz no es válido.")
    for tool in ("iw", "dumpcap", "tshark"):
        if shutil.which(tool) is None:
            raise LabError(f"Falta {tool}; instálalo antes de la prueba.")
    try:
        info = subprocess.run(
            ["iw", "dev", interface, "info"], capture_output=True,
            text=True, timeout=6, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LabError("No se pudo consultar la interfaz WiFi.") from error
    if info.returncode != 0:
        raise LabError("La interfaz indicada no aparece en iw dev.")
    type_match = re.search(r"(?m)^\s*type (\w+)\s*$", info.stdout)
    actual_type = type_match.group(1) if type_match else None
    if mode == "monitor" and actual_type != "monitor":
        raise LabError("La interfaz todavía no está en modo monitor.")
    if mode == "managed" and actual_type != "managed":
        raise LabError("La interfaz no está en modo gestionado (cliente conectado al router).")
    match = re.search(r"(?m)^\s*channel\s+(\d+)\b", info.stdout)
    if match is None:
        raise LabError("La interfaz no informa un canal activo; confírmalo antes de capturar.")
    if int(match.group(1)) != channel:
        raise LabError("El canal de la interfaz no coincide con el del router.")
    try:
        links = subprocess.run(
            ["dumpcap", "-i", interface, "-L"], capture_output=True,
            text=True, timeout=8, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LabError("No se pudo consultar el tipo de captura de dumpcap.") from error
    if links.returncode != 0:
        raise LabError("dumpcap no puede acceder a la interfaz; revisa sus permisos.")
    if mode == "monitor" and not re.search(r"802[._ ]?11", links.stdout, re.IGNORECASE):
        raise LabError("La interfaz no expone tramas 802.11 a dumpcap; ponla en modo monitor.")
    if mode == "managed" and not re.search(r"EN10MB|ethernet", links.stdout, re.IGNORECASE):
        raise LabError("La interfaz no expone tramas Ethernet a dumpcap; en modo cliente EAPOL llega como 0x888e.")


def _prompt(label: str, pattern: re.Pattern[str] | None = None) -> str:
    value = input(f"{label}: ").strip()
    if not value or (pattern is not None and not pattern.fullmatch(value)):
        raise LabError(f"Valor inválido para {label}.")
    return value


def _read_private_inputs() -> dict[str, str]:
    print("Los valores siguientes permanecen en esta sesión; no pegues claves WiFi.")
    asset = _prompt("assetId (alias del router)", ASSET)
    ssid = _prompt("SSID del router")
    actor = _prompt("Nombre de quien autoriza")
    radio = _prompt("BSSID del router (privado)", MAC).lower()
    client = _prompt("MAC WiFi del teléfono en esta red (privada)", MAC).lower()
    if radio == client:
        raise LabError("El BSSID y la MAC del teléfono deben ser distintos.")
    answer = input("Escribe AUTORIZO si router y teléfono son propios o autorizados: ").strip()
    if answer != "AUTORIZO":
        raise LabError("No se confirmó la autorización del laboratorio.")
    return {"asset": asset, "ssid": ssid, "actor": actor, "radio": radio, "client": client}


def _free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _request(url: str, token: str, body: dict | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    data = None if body is None else json.dumps(body).encode("utf-8")
    if data is not None:
        headers["Content-Type"] = "application/json"
    opener = build_opener(ProxyHandler({}))
    request = Request(url, data=data, headers=headers,
                      method="POST" if data is not None else "GET")
    try:
        with opener.open(request, timeout=5) as response:
            return json.load(response)
    except HTTPError as error:
        raise LabError(f"La API local rechazó la solicitud (HTTP {error.code}).") from error
    except (URLError, OSError, ValueError) as error:
        raise LabError("No se pudo consultar la API local.") from error


def _wait_for_api(url: str, process: subprocess.Popen[bytes]) -> None:
    deadline = monotonic() + 12
    while monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            with build_opener(ProxyHandler({})).open(url + "/health", timeout=1) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            sleep(0.15)
    raise LabError("La API temporal no inició; revisa las dependencias de Python.")


def execute(interface: str, channel: int, duration: int, mode: str = "monitor") -> int:
    radio_info(interface, channel, mode)
    values = _read_private_inputs()
    token = secrets.token_urlsafe(32)
    port = _free_loopback_port()
    origin = f"http://127.0.0.1:{port}"
    api_base = origin + "/api/v1"
    with TemporaryDirectory(prefix="wifiaudit-ep4-") as temp:
        private = Path(temp)
        os.chmod(private, 0o700)
        env = {**os.environ, "WIFIAUDIT_API_TOKEN": token,
               "WIFIAUDIT_DB_PATH": str(private / "lab.db")}
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app:create_app", "--factory",
             "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
            cwd=REPO_ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            _wait_for_api(origin, server)
            _request(api_base + "/networks", token, {
                "assetId": values["asset"], "ssid": values["ssid"],
                "channel": channel, "observedAt": datetime.now(timezone.utc).isoformat(),
                "source": "manual",
            })
            permission = _request(api_base + "/authorizations", token, {
                "assetId": values["asset"], "confirmed": True,
                "actorName": values["actor"], "scope": "controlledCapture",
                "validForMinutes": max(10, (duration // 60) + 5),
            })
            request = CaptureRequest(
                asset_id=values["asset"], authorization_id=permission["id"],
                client_ref="cliente-lab", session_id="sesion-" + secrets.token_hex(6),
                radio_bssid=values["radio"], client_mac=values["client"],
                timeout_seconds=duration, retention_hours=1,
            )
            validator = BackendCapturePermissionValidator(api_base)
            provider = DumpcapEapolProvider(interface, link_mode=mode)
            with patch.dict(os.environ, {"WIFIAUDIT_API_TOKEN": token}):
                with ControlledCaptureService(PrivateEvidenceStore(private / "evidence"), validator) as capture:
                    job = capture.start(request, provider)
                    if mode == "managed":
                        print("Captura iniciada. Reconecta SOLO esta PC a su propio router ahora "
                              "(p. ej. en otra terminal: nmcli dev disconnect <if> && nmcli dev connect <if>).")
                    else:
                        print("Captura iniciada. Reconecta manualmente SOLO el cliente propio (p. ej. el teléfono) ahora.")
                    try:
                        result = capture.wait(job, duration + 12)
                    except KeyboardInterrupt:
                        capture.cancel(job)
                        result = capture.wait(job, 5)
                    if result["status"] not in {"completed", "cancelled", "timedOut", "failed"}:
                        capture.cancel(job)
                        result = capture.wait(job, 5)
                    print(json.dumps(result, ensure_ascii=False, indent=2))
                    print("Diagnóstico local saneado (sin direcciones ni contenido de paquetes):")
                    diagnostics = provider.diagnostics
                    print(json.dumps(diagnostics if isinstance(diagnostics, dict) else {},
                                     ensure_ascii=False, indent=2))
                    print("El archivo de captura y la base privados se eliminan al salir.")
                    return 0 if result["status"] == "completed" else 2
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prueba presencial y acotada de EP4.")
    parser.add_argument("--interface", default="mon0", help="Interfaz de captura")
    parser.add_argument("--channel", type=int, required=True, help="Canal fijo del router propio")
    parser.add_argument("--duration", type=int, default=60, help="Segundos de captura (1 a 600)")
    parser.add_argument("--mode", choices=("monitor", "managed"), default="monitor",
                        help="monitor: cliente aparte (opción A); managed: esta PC es el cliente (opción B)")
    parser.add_argument("--execute", action="store_true", help="Solicitar autorización e iniciar captura")
    args = parser.parse_args(argv)
    if not 1 <= args.channel <= 196 or not 1 <= args.duration <= 600:
        parser.error("Canal 1-196 y duración 1-600 segundos.")
    try:
        if args.execute:
            return execute(args.interface, args.channel, args.duration, args.mode)
        radio_info(args.interface, args.channel, args.mode)
        print(f"Equipo listo para la prueba en modo {args.mode}. Sin --execute no se capturó tráfico.")
        return 0
    except (LabError, ValueError, OSError) as error:
        print(f"Prueba detenida: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
