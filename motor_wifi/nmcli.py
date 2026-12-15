"""Descubrimiento WiFi pasivo en Linux con NetworkManager (`nmcli`).

Equivalente de `netsh` para Linux: enumera redes visibles sin conectar ni
modificar perfiles y las convierte en el mismo `RawNetwork` que usa el resto
del motor, de modo que el filtrado de radios autorizados y el envío al backend
no cambian. `nmcli` entrega protocolo y autenticación, pero no siempre el
cifrado exacto (CCMP/GCMP); cuando falta queda como desconocido y la evaluación
lo trata con las reglas U0x. El cifrado fino requiere `iw scan` con privilegios.
"""

from __future__ import annotations

import subprocess

from .models import RawNetwork
from .netsh import ScanUnavailableError, _normalize_bssid, _security_fields

NMCLI_FIELDS = "SSID,BSSID,CHAN,SIGNAL,SECURITY"


def _split_terse(line: str) -> list[str]:
    """Separa una línea del modo terso de nmcli (`-t`), respetando `\\:` escapado."""

    fields: list[str] = []
    current: list[str] = []
    index = 0
    while index < len(line):
        char = line[index]
        if char == "\\" and index + 1 < len(line):
            current.append(line[index + 1])
            index += 2
            continue
        if char == ":":
            fields.append("".join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    fields.append("".join(current))
    return fields


def parse_nmcli_networks(output: str) -> list[RawNetwork]:
    """Interpreta `nmcli -t -f SSID,BSSID,CHAN,SIGNAL,SECURITY dev wifi list`."""

    networks: list[RawNetwork] = []
    for raw_line in output.splitlines():
        if not raw_line.strip():
            continue
        parts = _split_terse(raw_line)
        if len(parts) < 5:
            continue
        ssid, bssid, channel_text, signal_text, security = parts[0], parts[1], parts[2], parts[3], parts[4]
        if not ssid or ssid == "--" or not bssid:
            continue

        label = security.strip()
        if not label or label == "--":
            label = "OPEN"
        protocol, authentication = _security_fields(label)

        try:
            channel = int(channel_text)
        except ValueError:
            channel = None
        channel = channel if channel and 1 <= channel <= 233 else None

        try:
            percent = int(signal_text)
        except ValueError:
            percent = None
        percent = percent if percent is not None and 0 <= percent <= 100 else None

        networks.append(
            RawNetwork(
                ssid=ssid,
                bssid=_normalize_bssid(bssid),
                wifi_standard=None,
                security_protocol=protocol,
                authentication=authentication,
                cipher=None,
                channel=channel,
                signal_percent=percent,
            )
        )
    return networks


def run_nmcli_scan(timeout_seconds: int = 20) -> str:
    """Enumera redes visibles con nmcli. No conecta, desconecta ni cambia perfiles."""

    try:
        completed = subprocess.run(
            ["nmcli", "-t", "-f", NMCLI_FIELDS, "device", "wifi", "list", "--rescan", "auto"],
            capture_output=True,
            check=False,
            timeout=timeout_seconds,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise ScanUnavailableError("No se pudo ejecutar nmcli para el descubrimiento WiFi pasivo.") from error

    if completed.returncode != 0:
        raise ScanUnavailableError("nmcli no pudo enumerar redes WiFi; revisa NetworkManager y el adaptador.")
    return completed.stdout.decode("utf-8", errors="replace")
