import json
from pathlib import Path

from backend.app import create_app


def test_exported_contract_matches_api(tmp_path):
    app = create_app(tmp_path / "schema.db", "test-only-token-at-least-32-characters")
    exported = json.loads((Path(__file__).resolve().parents[1] / "docs/openapi.json").read_text(encoding="utf-8"))
    assert app.openapi() == exported, "Regenerar con python -m scripts.export_openapi"
    for path, operations in exported["paths"].items():
        if path.startswith("/api/v1/"):
            for operation in operations.values():
                assert operation["security"] == [{"HTTPBearer": []}]
                assert operation["responses"]["422"]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")
