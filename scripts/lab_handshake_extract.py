"""Extrae un handshake WPA2 de una captura propia a `handshake.json` para RF06.

Lee un pcapng capturado en modo monitor de un escenario **propio y autorizado**, localiza
el four-way handshake y escribe el material mínimo que necesita `lab_credential_test`
(PMK/MIC). No contacta la red ni captura: solo lee el archivo local con `tshark -T jsonraw`.

El `handshake.json` resultante contiene SSID, direcciones y nonces reales: es local y
privado; no lo subas a Git ni lo pegues en ningún chat.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


MIC_LEN = 16
NONCE_LEN = 32


class ExtractError(RuntimeError):
    """Error legible sin exponer material privado."""


def _mac_to_hex(value: str) -> str:
    compact = value.replace(":", "").replace("-", "").strip().lower()
    if len(compact) != 12 or any(c not in "0123456789abcdef" for c in compact):
        raise ExtractError("Dirección MAC inválida en la captura.")
    return compact


def _nonzero(hex_str: str) -> bool:
    return any(c != "0" for c in hex_str)


def build_handshake(messages: list[dict], ssid: str) -> dict:
    """Ensambla el handshake saneable a partir de mensajes EAPOL normalizados.

    Cada mensaje: ta, ra (12 hex), key_info (int), nonce (hex), mic (hex),
    eapol (hex de la trama EAPOL-Key) y mic_offset (byte del MIC dentro de eapol).
    """
    if not ssid or len(ssid.encode("utf-8")) > 32:
        raise ExtractError("SSID inválido para el handshake.")
    m1 = m2 = None
    for m in messages:
        has_mic = bool(m["key_info"] & 0x0100) and _nonzero(m["mic"])
        ack = bool(m["key_info"] & 0x0080)
        nonce_set = _nonzero(m["nonce"])
        if not has_mic and ack and nonce_set and m1 is None:
            m1 = m  # Mensaje 1: ANonce, sin MIC, del AP.
        elif has_mic and not ack and nonce_set and m2 is None:
            m2 = m  # Mensaje 2: SNonce, con MIC, del cliente.
    if m2 is None:
        raise ExtractError("No se encontró el mensaje 2 del handshake (con MIC y SNonce).")
    anonce = m1["nonce"] if m1 else None
    if anonce is None:
        raise ExtractError("No se encontró el ANonce (mensaje 1 o 3) del handshake.")
    if len(m2["nonce"]) != NONCE_LEN * 2 or len(anonce) != NONCE_LEN * 2:
        raise ExtractError("Los nonces no tienen 32 bytes.")
    if len(m2["mic"]) != MIC_LEN * 2:
        raise ExtractError("El MIC no tiene 16 bytes.")
    frame = bytearray.fromhex(m2["eapol"])
    off = m2["mic_offset"]
    if off < 0 or off + MIC_LEN > len(frame):
        raise ExtractError("El desplazamiento del MIC cae fuera de la trama EAPOL.")
    frame[off:off + MIC_LEN] = b"\x00" * MIC_LEN  # MIC a ceros para el cálculo.
    return {
        "ssid": ssid,
        "apMac": m2["ra"],
        "clientMac": m2["ta"],
        "anonce": anonce,
        "snonce": m2["nonce"],
        "eapolFrame": frame.hex(),
        "mic": m2["mic"],
        "keyVersion": m2["key_info"] & 0x0007,
    }


def _walk(node, want: str, raw: bool):
    """Recorre el árbol jsonraw de tshark y cede valores cuya clave contiene `want`."""
    if isinstance(node, dict):
        for key, value in node.items():
            is_raw = key.endswith("_raw")
            if want in key and is_raw == raw:
                yield value
            yield from _walk(value, want, raw)
    elif isinstance(node, list):
        for item in node:
            yield from _walk(item, want, raw)


def _first_raw(layers, want):
    for value in _walk(layers, want, raw=True):
        if isinstance(value, list) and value and isinstance(value[0], str):
            return value  # [hex, pos, size, ...]
    return None


def _raw_exact(node, key_name):
    """Devuelve el arreglo raw cuya clave es exactamente `key_name` (p. ej. eapol_raw)."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == key_name and isinstance(value, list) and value and isinstance(value[0], str):
                return value
            found = _raw_exact(value, key_name)
            if found is not None:
                return found
    elif isinstance(node, list):
        for item in node:
            found = _raw_exact(item, key_name)
            if found is not None:
                return found
    return None


def _first_val(layers, want):
    for value in _walk(layers, want, raw=False):
        if isinstance(value, str):
            return value
    return None


def _address(layers, keys):
    """Dirección MAC desde el valor normal o, si falta (jsonraw), desde `*_raw`."""
    for key in keys:
        for value in (_first_val(layers, key), None):
            if value:
                try:
                    return _mac_to_hex(value)
                except ExtractError:
                    pass
        raw = _first_raw(layers, key + "_raw")
        if raw:
            try:
                return _mac_to_hex(raw[0])
            except ExtractError:
                pass
    return None


def _mic_offset(eapol_hex, mic_hex, mic_pos, eapol_pos):
    """Ubica el MIC dentro de la trama EAPOL: por posición si cuadra, si no por contenido."""
    frame = bytes.fromhex(eapol_hex)
    mic = bytes.fromhex(mic_hex)
    by_pos = mic_pos - eapol_pos
    if 0 <= by_pos and frame[by_pos:by_pos + len(mic)] == mic:
        return by_pos
    return frame.find(mic)  # respaldo por contenido (como fix_hs del laboratorio)


def parse_packets(packets: list) -> list[dict]:
    """Convierte la salida jsonraw de tshark en mensajes EAPOL normalizados."""
    messages = []
    for packet in packets:
        layers = packet.get("_source", {}).get("layers", {}) if isinstance(packet, dict) else {}
        eapol = _raw_exact(layers, "eapol_raw")
        mic = _first_raw(layers, "keydes.mic")
        nonce = _first_raw(layers, "keydes.nonce")
        key_info = _first_raw(layers, "keydes.key_info")
        # Monitor: tramas 802.11 (wlan.ta/ra). Gestionado: tramas Ethernet (eth.src/dst).
        ta = _address(layers, ["wlan.ta", "wlan.sa", "eth.src"])
        ra = _address(layers, ["wlan.ra", "wlan.da", "eth.dst"])
        if not all((eapol, mic, nonce, key_info, ta, ra)):
            continue
        offset = _mic_offset(eapol[0], mic[0], int(mic[1]), int(eapol[1]))
        if offset < 0:
            continue  # no se pudo ubicar el MIC en esta trama
        messages.append({
            "ta": ta, "ra": ra,
            "key_info": int(key_info[0], 16),
            "nonce": nonce[0].lower(),
            "mic": mic[0].lower(),
            "eapol": eapol[0].lower(),
            "mic_offset": offset,
        })
    return messages


def extract(capture: Path, ssid: str) -> dict:
    if shutil.which("tshark") is None:
        raise ExtractError("Falta tshark; instálalo antes de extraer el handshake.")
    try:
        completed = subprocess.run(
            ["tshark", "-r", str(capture), "-Y", "eapol", "-T", "jsonraw"],
            capture_output=True, timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ExtractError("No se pudo leer la captura con tshark.") from error
    if completed.returncode != 0:
        raise ExtractError("tshark no pudo procesar la captura; revisa el archivo.")
    try:
        packets = json.loads(completed.stdout or b"[]")
    except (ValueError, UnicodeDecodeError) as error:
        raise ExtractError("La salida de tshark no se pudo interpretar.") from error
    return build_handshake(parse_packets(packets), ssid)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extrae un handshake WPA2 a handshake.json (RF06).")
    parser.add_argument("--capture", required=True, help="pcapng capturado en modo monitor")
    parser.add_argument("--ssid", required=True, help="SSID del radio propio (queda solo en el JSON local)")
    parser.add_argument("--out", default="handshake.json", help="Archivo de salida local")
    args = parser.parse_args(argv)
    try:
        handshake = extract(Path(args.capture), args.ssid)
    except ExtractError as error:
        print(f"Extracción detenida: {error}", file=sys.stderr)
        return 2
    Path(args.out).write_text(json.dumps(handshake), encoding="utf-8")
    print(f"handshake.json escrito en {args.out} (keyVersion={handshake['keyVersion']}). "
          "Es local y privado; no lo subas a Git.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
