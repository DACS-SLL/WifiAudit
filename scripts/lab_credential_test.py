"""Ejecutor local de la prueba de diccionario (RF06/RF08) sobre un handshake propio.

Lee un handshake ya capturado (archivo JSON local con material privado) y un diccionario
local, confirma el permiso `controlledCredentialTest` en una API temporal en loopback,
ejecuta la recuperación y registra en `/jobs` un resultado saneado: tiempo y si hubo
recuperación, nunca la contraseña. No captura tráfico ni toca el adaptador.

El JSON del handshake se mantiene solo en el equipo; extráelo con tshark siguiendo la
guía y no lo subas a Git ni lo pegues en ningún chat.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from backend.controlled import DictionaryValidationError, validate_dictionary
from motor_wifi.credential_test import (
    CredentialTestError, CredentialTestService, Handshake, MAX_CREDENTIAL_TEST_SECONDS,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class LabError(RuntimeError):
    """Error legible sin revelar material privado."""


def load_handshake(path: Path) -> Handshake:
    """Carga un handshake saneado desde un JSON local con campos en hexadecimal."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise LabError("No se pudo leer el JSON del handshake.") from error
    if not isinstance(data, dict):
        raise LabError("El JSON del handshake no tiene el formato esperado.")
    try:
        return Handshake(
            ssid=data["ssid"],
            ap_mac=bytes.fromhex(data["apMac"]),
            client_mac=bytes.fromhex(data["clientMac"]),
            anonce=bytes.fromhex(data["anonce"]),
            snonce=bytes.fromhex(data["snonce"]),
            eapol_frame=bytes.fromhex(data["eapolFrame"]),
            mic=bytes.fromhex(data["mic"]),
            key_version=int(data["keyVersion"]),
        )
    except (KeyError, ValueError, TypeError) as error:
        raise LabError("El JSON del handshake tiene campos ausentes o mal formados.") from error


def load_dictionary(path: Path) -> tuple[list[str], object]:
    """Valida el diccionario local y devuelve sus entradas y metadatos."""
    try:
        content = path.read_bytes()
    except OSError as error:
        raise LabError("No se pudo leer el archivo de diccionario.") from error
    try:
        metadata = validate_dictionary(path.stem[:80] or "diccionario", content)
    except DictionaryValidationError as error:
        raise LabError(f"Diccionario inválido: {error}") from error
    entries = content.decode("utf-8-sig").splitlines()
    return entries, metadata


def run_credential_test(handshake: Handshake, entries: list[str], timeout: int):
    """Ejecuta la recuperación con el proveedor real y devuelve el resultado saneado."""
    return CredentialTestService(timeout_seconds=timeout).run(handshake, entries)


def _prompt(label: str) -> str:
    value = input(f"{label}: ").strip()
    if not value:
        raise LabError(f"Valor requerido para {label}.")
    return value


def _free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _request(url: str, token: str, body: dict | None = None, content: bytes | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    data = content if content is not None else (None if body is None else json.dumps(body).encode("utf-8"))
    if content is not None:
        headers["Content-Type"] = "text/plain; charset=utf-8"
    elif data is not None:
        headers["Content-Type"] = "application/json"
    opener = build_opener(ProxyHandler({}))
    request = Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with opener.open(request, timeout=5) as response:
            return json.load(response)
    except HTTPError as error:
        raise LabError(f"La API local rechazó la solicitud (HTTP {error.code}).") from error
    except (URLError, OSError, ValueError) as error:
        raise LabError("No se pudo consultar la API local.") from error


def _wait_for_api(url: str, process: subprocess.Popen) -> None:
    deadline = monotonic() + 12
    while monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            with build_opener(ProxyHandler({})).open(url + "/health", timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, OSError):
            sleep(0.15)
    raise LabError("La API temporal no inició; revisa las dependencias de Python.")


def execute(capture_path: Path, dictionary_path: Path, timeout: int) -> int:
    handshake = load_handshake(capture_path)
    entries, metadata = load_dictionary(dictionary_path)
    print("Los valores siguientes permanecen en esta sesión; no pegues claves ni el handshake.")
    asset = _prompt("assetId (alias del radio)")
    actor = _prompt("Nombre de quien autoriza")
    capture_ref = _prompt("referenceId público de la captura EP4")
    if input("Escribe AUTORIZO si el radio y el cliente son propios o autorizados: ").strip() != "AUTORIZO":
        raise LabError("No se confirmó la autorización del laboratorio.")

    token = secrets.token_urlsafe(32)
    port = _free_loopback_port()
    origin = f"http://127.0.0.1:{port}"
    api = origin + "/api/v1"
    with TemporaryDirectory(prefix="wifiaudit-dc5-") as temp:
        private = Path(temp)
        os.chmod(private, 0o700)
        env = {**os.environ, "WIFIAUDIT_API_TOKEN": token, "WIFIAUDIT_DB_PATH": str(private / "lab.db")}
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app:create_app", "--factory",
             "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
            cwd=REPO_ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            _wait_for_api(origin, server)
            _request(api + "/networks", token, {
                "assetId": asset, "ssid": handshake.ssid,
                "observedAt": datetime.now(timezone.utc).isoformat(), "source": "manual",
            })
            dictionary = _request(api + f"/dictionaries?name={metadata.name}", token,
                                  content=dictionary_path.read_bytes())
            permission = _request(api + "/authorizations", token, {
                "assetId": asset, "confirmed": True, "actorName": actor,
                "scope": "controlledCredentialTest", "validForMinutes": max(10, timeout // 60 + 5),
            })
            outcome = run_credential_test(handshake, entries, timeout)
            job = _request(api + "/jobs", token, {
                "assetId": asset, "authorizationId": permission["id"],
                "dictionaryId": dictionary["id"], "captureReferenceId": capture_ref,
                "result": {
                    "status": outcome.status, "recovered": outcome.recovered,
                    "attempts": outcome.attempts, "entriesTested": outcome.entries_tested,
                    "elapsedMs": outcome.elapsed_ms, "secretRef": outcome.secret_ref,
                    "errorCode": outcome.error_code,
                },
            })
            print(json.dumps({k: job[k] for k in (
                "id", "status", "recovered", "attempts", "entriesTested",
                "elapsedMs", "secretRef", "dictionaryRef", "captureReferenceId",
            )}, ensure_ascii=False, indent=2))
            print("La contraseña nunca se registra ni se imprime. La base temporal se elimina al salir.")
            return 0 if outcome.status == "completed" else 2
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prueba de diccionario controlada (RF06/RF08).")
    parser.add_argument("--capture", required=True, help="JSON local del handshake saneado")
    parser.add_argument("--dictionary", required=True, help="Archivo de diccionario local (UTF-8)")
    parser.add_argument("--timeout", type=int, default=MAX_CREDENTIAL_TEST_SECONDS,
                        help="Límite en segundos (1 a 600)")
    parser.add_argument("--execute", action="store_true", help="Confirmar permiso y ejecutar la prueba")
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= MAX_CREDENTIAL_TEST_SECONDS:
        parser.error("El límite debe estar entre 1 y 600 segundos.")
    try:
        capture_path = Path(args.capture)
        dictionary_path = Path(args.dictionary)
        if args.execute:
            return execute(capture_path, dictionary_path, args.timeout)
        load_handshake(capture_path)
        entries, _ = load_dictionary(dictionary_path)
        print(f"Handshake y diccionario válidos ({len(entries)} entradas). "
              "Sin --execute no se ejecutó la prueba.")
        return 0
    except (LabError, CredentialTestError) as error:
        print(f"Prueba detenida: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
