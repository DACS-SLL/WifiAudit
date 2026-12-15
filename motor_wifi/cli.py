from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from pathlib import Path

from .discovery import AuthorizationError, discover_authorized_networks, load_authorization
from .netsh import ScanUnavailableError, parse_netsh_networks, run_netsh_scan
from .nmcli import parse_nmcli_networks, run_nmcli_scan
from .permissions import (
    SubmissionError, check_live_permissions, fetch_inventory_baselines,
    submit_observations, submit_suspicious_alerts,
)
from .suspicious_ap import evaluate_suspicious_scan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Descubre únicamente radios WiFi autorizados.")
    parser.add_argument("--authorization", required=True, help="JSON local con alcance passiveDiscovery.")
    parser.add_argument("--input", help="Salida de escaneo saneada (netsh o nmcli); si se omite se escanea en vivo según --scanner.")
    parser.add_argument("--scanner", choices=("auto", "netsh", "nmcli"), default="auto",
                        help="Herramienta de escaneo: netsh (Windows) o nmcli (Linux). auto la elige por el sistema.")
    parser.add_argument("--api-base", default="http://127.0.0.1:8000/api/v1",
                        help="API local que valida permisos y guarda escaneos reales.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        authorization = load_authorization(args.authorization)
        inventory_baselines = {}
        if not args.input:
            check_live_permissions(authorization, args.api_base)
            if os.getenv("WIFIAUDIT_ALERT_SALT", ""):
                inventory_baselines = fetch_inventory_baselines(authorization, args.api_base)
        scanner = args.scanner if args.scanner != "auto" else ("netsh" if platform.system() == "Windows" else "nmcli")
        if scanner == "nmcli":
            raw_output = Path(args.input).read_text(encoding="utf-8") if args.input else run_nmcli_scan()
            raw_networks = parse_nmcli_networks(raw_output)
        else:
            raw_output = Path(args.input).read_text(encoding="utf-8") if args.input else run_netsh_scan()
            raw_networks = parse_netsh_networks(raw_output)
        alert_salt = os.getenv("WIFIAUDIT_ALERT_SALT", "")
        if alert_salt and len(alert_salt) < 16:
            raise AuthorizationError("WIFIAUDIT_ALERT_SALT debe tener al menos 16 caracteres.")
        alerts = ([] if args.input or not alert_salt else evaluate_suspicious_scan(
            raw_networks, authorization, inventory_baselines,
            local_salt=alert_salt
        ))
        observations = discover_authorized_networks(raw_networks, authorization,
                                                    source="synthetic" if args.input else "detected")
    except (AuthorizationError, ScanUnavailableError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    try:
        if args.input:
            result = [item.to_dict() for item in observations]
        else:
            result = submit_observations(observations, args.api_base)
            if alerts:
                submit_suspicious_alerts(alerts, args.api_base)
    except (AuthorizationError, SubmissionError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 3

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
