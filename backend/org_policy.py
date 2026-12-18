"""Política local firmada por el auditor jefe para el modo instalable."""

from __future__ import annotations

from hashlib import sha256
from hmac import compare_digest, new as hmac_new
from pathlib import Path
import json

from backend.rules import evaluate as default_evaluate


SAMPLES = {
    "N01": {"securityProtocol": "WIRED"},
    "R01": {"securityProtocol": "OPEN"},
    "R02": {"securityProtocol": "WEP"},
    "U01": {"securityProtocol": "WPA2", "cipher": "SAE"},
    "U02": {},
    "U03": {"securityProtocol": "WPA2"},
    "R03": {"securityProtocol": "WPA2/WPA3", "cipher": "CCMP"},
    "R04": {"securityProtocol": "WPA2", "cipher": "CCMP"},
}
ALLOWED_LEVELS = {
    "N01": {"notApplicable"},
    "R01": {"highRisk"}, "R02": {"highRisk"},
    "U01": {"unknown"}, "U02": {"unknown"}, "U03": {"unknown"},
    "R03": {"review", "highRisk"}, "R04": {"review", "highRisk"},
}


DEFAULT_NAMES = {
    "N01": "Conexión cableada",
    "R01": "Red abierta",
    "R02": "Protocolo o cifrado heredado",
    "U01": "SAE informado como cifrado",
    "U02": "Protocolo ausente o no cubierto",
    "U03": "Cifrado ausente o ambiguo",
    "R03": "Modo de transición WPA2/WPA3",
    "R04": "WPA2/WPA3 con cifrado moderno",
}


def template(organization: str) -> dict:
    return {
        "organization": organization,
        "version": "org-1.0.0",
        "rules": {
            rule_id: {
                "name": DEFAULT_NAMES[rule_id],
                **{key: default_evaluate(sample)[key]
                   for key in ("level", "explanation", "recommendations", "limitations")},
            }
            for rule_id, sample in SAMPLES.items()
        },
    }


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign(payload: dict, chief_token: str) -> dict:
    validate(payload)
    if len(chief_token) < 32:
        raise ValueError("La credencial del jefe debe tener al menos 32 caracteres aleatorios.")
    signature = hmac_new(chief_token.encode("utf-8"), canonical(payload), sha256).hexdigest()
    return {"policy": payload, "signature": signature}


def validate(payload: dict) -> None:
    if not isinstance(payload, dict) or set(payload) != {"organization", "version", "rules"}:
        raise ValueError("La política debe incluir organization, version y rules.")
    for key in ("organization", "version"):
        if not isinstance(payload[key], str) or not 1 <= len(payload[key].strip()) <= 120:
            raise ValueError(f"{key} debe ser texto no vacío de hasta 120 caracteres.")
    rules = payload["rules"]
    if not isinstance(rules, dict) or set(rules) != set(SAMPLES):
        raise ValueError("La política debe registrar exactamente las ocho reglas N01/R01/R02/U01/U02/U03/R03/R04.")
    required = {"level", "explanation", "recommendations", "limitations"}
    for rule_id, rule in rules.items():
        if not isinstance(rule, dict) or not required.issubset(rule) or (set(rule) - required - {"name"}):
            raise ValueError(f"La regla {rule_id} está incompleta.")
        if "name" in rule and (not isinstance(rule["name"], str) or not 1 <= len(rule["name"].strip()) <= 120):
            raise ValueError(f"El nombre descriptivo de {rule_id} debe ser texto de hasta 120 caracteres.")
        if not isinstance(rule["level"], str) or rule["level"] not in ALLOWED_LEVELS[rule_id]:
            raise ValueError(f"La regla {rule_id} no puede reducir su clasificación mínima.")
        if not isinstance(rule["explanation"], str) or not 1 <= len(rule["explanation"].strip()) <= 500:
            raise ValueError(f"La explicación de {rule_id} es inválida.")
        for key in ("recommendations", "limitations"):
            values = rule[key]
            if (not isinstance(values, list) or not 1 <= len(values) <= 10
                    or any(not isinstance(value, str) or not 1 <= len(value.strip()) <= 500 for value in values)):
                raise ValueError(f"{key} de {rule_id} requiere entre 1 y 10 textos no vacíos.")


class OrganizationPolicy:
    def __init__(self, payload: dict):
        validate(payload)
        self.payload = payload

    def evaluate(self, network: dict) -> dict:
        base = default_evaluate(network)
        configured = self.payload["rules"][base["ruleId"]]
        return {
            "ruleId": base["ruleId"],
            "rulesVersion": self.payload["version"],
            "level": configured["level"],
            "explanation": configured["explanation"],
            "recommendations": list(configured["recommendations"]),
            "limitations": list(dict.fromkeys([*configured["limitations"], *base["limitations"]])),
        }


def load(path: str | Path, chief_token: str) -> OrganizationPolicy:
    try:
        package = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("No se pudo leer la política de la organización.") from error
    if not isinstance(package, dict) or set(package) != {"policy", "signature"}:
        raise ValueError("La política firmada está incompleta.")
    payload = package["policy"]
    validate(payload)
    expected = hmac_new(chief_token.encode("utf-8"), canonical(payload), sha256).hexdigest()
    if not isinstance(package["signature"], str) or not compare_digest(package["signature"], expected):
        raise ValueError("La firma de la política no corresponde a la credencial del auditor jefe.")
    return OrganizationPolicy(payload)
