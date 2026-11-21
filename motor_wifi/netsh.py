from __future__ import annotations

import locale
import re
import subprocess
import unicodedata

from .models import RawNetwork


class ScanUnavailableError(RuntimeError):
    pass


def _decode_netsh_output(value: bytes) -> str:
    """Prefiere UTF-8 moderno y conserva compatibilidad con consolas OEM heredadas."""

    encodings = ("utf-8-sig", locale.getpreferredencoding(False), "cp850")
    for encoding in dict.fromkeys(encodings):
        try:
            return value.decode(encoding)
        except UnicodeDecodeError:
            continue
    return value.decode(locale.getpreferredencoding(False), errors="replace")


def _plain(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).strip().lower()


def _normalize_bssid(value: str) -> str:
    compact = re.sub(r"[^0-9a-fA-F]", "", value).lower()
    if len(compact) != 12:
        return value.strip().lower()
    return ":".join(compact[index : index + 2] for index in range(0, 12, 2))


def _security_fields(authentication_label: str | None) -> tuple[str | None, str | None]:
    if not authentication_label:
        return None, None

    normalized = _plain(authentication_label).upper()
    if "WPA3" in normalized and "WPA2" in normalized:
        protocol = "WPA2/WPA3"
    elif "WPA3" in normalized:
        protocol = "WPA3"
    elif "WPA2" in normalized:
        protocol = "WPA2"
    elif re.search(r"\bWPA\b", normalized):
        protocol = "WPA"
    elif "WEP" in normalized:
        protocol = "WEP"
    elif "ABIERTA" in normalized or "OPEN" in normalized:
        protocol = "OPEN"
    else:
        protocol = None

    if "SAE" in normalized:
        authentication = "SAE"
    elif "PSK" in normalized:
        authentication = "PSK"
    elif "PERSONAL" in normalized:
        authentication = "PERSONAL"
    elif "EMPRESARIAL" in normalized or "ENTERPRISE" in normalized:
        authentication = "ENTERPRISE"
    elif protocol == "OPEN":
        authentication = "OPEN"
    else:
        authentication = authentication_label.strip().upper()[:40]
    return protocol, authentication


def parse_netsh_networks(output: str) -> list[RawNetwork]:
    """Interpreta `netsh wlan show networks mode=bssid` en español o inglés."""

    networks: list[RawNetwork] = []
    ssid: str | None = None
    auth_label: str | None = None
    cipher: str | None = None
    radio: dict[str, object] | None = None

    def flush_radio() -> None:
        nonlocal radio
        if not ssid or not radio or not radio.get("bssid"):
            radio = None
            return
        protocol, authentication = _security_fields(auth_label)
        networks.append(
            RawNetwork(
                ssid=ssid,
                bssid=str(radio["bssid"]),
                wifi_standard=radio.get("wifi_standard"),
                security_protocol=protocol,
                authentication=authentication,
                cipher=cipher.strip().upper() if cipher else None,
                channel=radio.get("channel"),
                signal_percent=radio.get("signal_percent"),
            )
        )
        radio = None

    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or ":" not in line:
            continue

        key, value = (part.strip() for part in line.split(":", 1))
        plain_key = _plain(key)

        if re.fullmatch(r"ssid\s+\d+", plain_key):
            flush_radio()
            ssid = value
            auth_label = None
            cipher = None
            continue
        if re.fullmatch(r"bssid\s+\d+", plain_key):
            flush_radio()
            radio = {"bssid": _normalize_bssid(value)}
            continue
        if plain_key in {"autenticacion", "authentication"}:
            auth_label = value
            continue
        if plain_key in {"cifrado", "encryption"}:
            cipher = value
            continue
        if radio is None:
            continue
        if plain_key in {"tipo de radio", "radio type"}:
            radio["wifi_standard"] = value.lower()
        elif plain_key in {"canal", "channel"}:
            try:
                parsed_channel = int(value)
            except ValueError:
                parsed_channel = None
            radio["channel"] = parsed_channel if parsed_channel and 1 <= parsed_channel <= 233 else None
        elif plain_key in {"senal", "signal"}:
            match = re.search(r"(\d{1,3})\s*%", value)
            if match:
                percent = int(match.group(1))
                radio["signal_percent"] = percent if 0 <= percent <= 100 else None

    flush_radio()
    return networks


def run_netsh_scan(timeout_seconds: int = 20) -> str:
    """Enumera redes visibles. No conecta, desconecta ni modifica perfiles."""

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        completed = subprocess.run(
            ["netsh", "wlan", "show", "networks", "mode=bssid"],
            capture_output=True,
            check=False,
            timeout=timeout_seconds,
            creationflags=creation_flags,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise ScanUnavailableError("No se pudo ejecutar el descubrimiento WiFi pasivo.") from error

    if completed.returncode != 0:
        raise ScanUnavailableError("netsh no pudo enumerar redes WiFi; revisa el adaptador y el servicio WLAN.")
    return _decode_netsh_output(completed.stdout)
