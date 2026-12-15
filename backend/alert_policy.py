"""Catálogo local de indicadores de alerta que el personal de TI ancla a su estándar.

El motor calcula los indicadores comparando una observación con la línea base
autorizada; aquí el laboratorio define, por indicador, qué significa según su
estándar de seguridad y qué hacer. La vista de alertas usa este catálogo.
"""

from __future__ import annotations

VERSION = "alertas-1.0.0"

INDICATOR_IDS = (
    "unknownRadioForAuthorizedSsid",
    "securityDowngrade",
    "securityMismatch",
    "cipherMismatch",
    "unexpectedChannel",
    "abruptSignalChange",
)

DEFAULT_INDICATORS = {
    "unknownRadioForAuthorizedSsid": {
        "label": "Radio no inventariado con el SSID autorizado",
        "explanation": "Un punto de acceso anuncia el SSID del laboratorio con un BSSID que no está en el inventario autorizado.",
        "recommendation": "Verifica en sitio si es un equipo propio (extensor o reemplazo) y regístralo; si no lo reconoces, trátalo como posible punto no autorizado y aíslalo.",
    },
    "securityDowngrade": {
        "label": "Protección por debajo del estándar",
        "explanation": "El radio ofrece una protección más débil que la que fija el estándar del laboratorio para ese SSID.",
        "recommendation": "Restablece el protocolo y el cifrado del estándar en el equipo y confirma que ningún otro dispositivo esté degradando la red.",
    },
    "securityMismatch": {
        "label": "Protección distinta a la del estándar",
        "explanation": "La protección anunciada no coincide con la del estándar y no puede ordenarse como más débil.",
        "recommendation": "Revisa la configuración efectiva del equipo frente al estándar del laboratorio.",
    },
    "cipherMismatch": {
        "label": "Cifrado distinto al del estándar",
        "explanation": "El cifrado observado difiere del que define el estándar para ese SSID.",
        "recommendation": "Comprueba el cifrado real del equipo y alinéalo con el estándar.",
    },
    "unexpectedChannel": {
        "label": "Canal fuera de lo previsto",
        "explanation": "El radio opera en un canal que no está entre los previstos para ese SSID.",
        "recommendation": "Confirma si el cambio de canal es legítimo; un canal inusual puede indicar un equipo distinto.",
    },
    "abruptSignalChange": {
        "label": "Cambio brusco de señal",
        "explanation": "La señal cambió de forma abrupta respecto a la típica del inventario.",
        "recommendation": "Contrasta con la posición y el momento de la medición antes de concluir; puede ser un falso positivo.",
    },
}


def template() -> dict:
    return {"version": VERSION, "indicators": {key: dict(value) for key, value in DEFAULT_INDICATORS.items()}}


def validate(payload: dict) -> None:
    if not isinstance(payload, dict) or set(payload) != {"version", "indicators"}:
        raise ValueError("El catálogo de alertas debe incluir version e indicators.")
    if not isinstance(payload["version"], str) or not 1 <= len(payload["version"].strip()) <= 120:
        raise ValueError("version debe ser texto no vacío de hasta 120 caracteres.")
    indicators = payload["indicators"]
    if not isinstance(indicators, dict) or set(indicators) != set(INDICATOR_IDS):
        raise ValueError("El catálogo debe registrar exactamente los seis indicadores del motor.")
    for indicator_id, indicator in indicators.items():
        if not isinstance(indicator, dict) or set(indicator) != {"label", "explanation", "recommendation"}:
            raise ValueError(f"El indicador {indicator_id} está incompleto.")
        for key in ("label", "explanation", "recommendation"):
            if not isinstance(indicator[key], str) or not 1 <= len(indicator[key].strip()) <= 500:
                raise ValueError(f"{key} de {indicator_id} debe ser texto no vacío de hasta 500 caracteres.")
