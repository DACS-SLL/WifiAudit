"""Exporta el contrato ejecutable sin abrir puerto ni crear una base permanente."""

import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

from backend.app import create_app


def run():
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as temporary:
        app = create_app(Path(temporary) / "schema.db", secrets.token_urlsafe(32))
        (root / "docs" / "openapi.json").write_text(
            json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print("Contrato exportado a docs/openapi.json")


if __name__ == "__main__":
    run()
