"""Registro privado de reglas y permisos por el auditor jefe."""

from __future__ import annotations

from getpass import getpass
from pathlib import Path
from urllib.request import Request, urlopen
import argparse
import json
import os
import sys

from backend.org_policy import sign, template


def main(argv=None):
    parser = argparse.ArgumentParser(description="Configura el modo instalable de WiFiAudit.")
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("template", help="Crea una plantilla editable de reglas de organización.")
    create.add_argument("output", type=Path)
    create.add_argument("--organization", required=True)
    approve = sub.add_parser("sign", help="Firma una plantilla revisada por el auditor jefe.")
    approve.add_argument("input", type=Path)
    approve.add_argument("output", type=Path)
    authorize = sub.add_parser("authorize", help="Registra un permiso aprobado por el jefe en la API local.")
    authorize.add_argument("asset_id")
    authorize.add_argument("--actor", required=True)
    authorize.add_argument("--scope", choices=("passiveDiscovery", "configurationAssessment", "controlledCapture", "controlledCredentialTest"), required=True)
    authorize.add_argument("--minutes", type=int, default=60)
    args = parser.parse_args(argv)
    try:
        if args.action == "template":
            args.output.write_text(json.dumps(template(args.organization), ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Plantilla creada: {args.output}")
            return 0
        chief = getpass("Credencial del auditor jefe (no se mostrará): ")
        if args.action == "sign":
            payload = json.loads(args.input.read_text(encoding="utf-8"))
            args.output.write_text(json.dumps(sign(payload, chief), ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Política firmada: {args.output}")
            return 0
        api_token = os.environ.get("WIFIAUDIT_API_TOKEN", "")
        if len(api_token) < 32 or not 1 <= args.minutes <= 1440:
            raise ValueError("Configura el token de API y una vigencia de 1 a 1440 minutos.")
        body = {
            "assetId": args.asset_id, "actorName": args.actor, "scope": args.scope,
            "confirmed": True, "validForMinutes": args.minutes,
        }
        request = Request(
            "http://127.0.0.1:8000/api/v1/authorizations",
            data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Authorization": f"Bearer {api_token}", "X-WiFiAudit-Chief-Token": chief,
                     "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            record = json.load(response)
        print(json.dumps({key: record[key] for key in ("id", "assetId", "scope", "expiresAt")}, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
