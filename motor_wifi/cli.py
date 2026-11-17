from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .discovery import AuthorizationError, discover_authorized_networks, load_authorization
from .netsh import ScanUnavailableError, parse_netsh_networks, run_netsh_scan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Descubre únicamente radios WiFi autorizados.")
    parser.add_argument("--authorization", required=True, help="JSON local con alcance passiveDiscovery.")
    parser.add_argument("--input", help="Salida netsh saneada; si se omite se ejecuta netsh en Windows.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        authorization = load_authorization(args.authorization)
        raw_output = Path(args.input).read_text(encoding="utf-8") if args.input else run_netsh_scan()
        raw_networks = parse_netsh_networks(raw_output)
        observations = discover_authorized_networks(raw_networks, authorization)
    except (AuthorizationError, ScanUnavailableError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(json.dumps([item.to_dict() for item in observations], ensure_ascii=False, indent=2))
    return 0
