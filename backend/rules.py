"""Política de evaluación de metadatos; no verifica contraseñas ni captura tráfico."""

import re


RULES_VERSION = "2.0.0"
LIMITATIONS = [
    "Evalúa únicamente los metadatos suministrados; no verifica su origen ni realiza captura inalámbrica.",
    "No mide fortaleza de contraseña ni garantiza ausencia de vulnerabilidades o suplantación.",
    "No comprueba firmware, PMF, WPS ni políticas de acceso; requieren evidencia adicional.",
]


def normalize(value):
    return str(value or "").strip().upper()


def evaluate(network):
    protocol = normalize(network.get("securityProtocol"))
    cipher = normalize(network.get("cipher"))
    cipher_tokens = set(re.split(r"[^A-Z0-9]+", cipher))

    def result(rule, level, explanation, recommendation):
        return {
            "ruleId": rule, "rulesVersion": RULES_VERSION, "level": level,
            "explanation": explanation, "recommendations": [recommendation],
            "limitations": list(LIMITATIONS),
        }

    if protocol in {"CABLEADA", "WIRED", "ETHERNET"}:
        return result("N01", "notApplicable", "La observación corresponde a una conexión cableada.",
                      "Aplicar una evaluación específica de red cableada.")
    if protocol in {"ABIERTA", "OPEN"}:
        return result("R01", "highRisk", "La red se declara abierta, sin protección de acceso WiFi.",
                      "Configurar WPA3 o WPA2 compatible con el laboratorio y verificar el cifrado.")
    if protocol in {"WEP", "WPA", "WPA1", "WPA/WPA2"} or "TKIP" in cipher_tokens:
        return result("R02", "highRisk", "Se observa un protocolo heredado o cifrado TKIP.",
                      "Retirar WEP, WPA y TKIP; verificar compatibilidad antes de migrar la configuración.")
    if cipher == "SAE":
        return result("U01", "unknown", "SAE describe autenticación, no el cifrado observado.",
                      "Registrar SAE en authentication y obtener el cifrado sin inferirlo.")
    if protocol not in {"WPA2", "WPA3", "WPA2/WPA3"}:
        return result("U02", "unknown", "El protocolo está ausente o no está cubierto por esta versión de reglas.",
                      "Completar o verificar el protocolo con la evidencia del laboratorio.")
    if cipher not in {"CCMP", "CCMP-128", "CCMP-256", "GCMP", "GCMP-128", "GCMP-256"}:
        return result("U03", "unknown", "El cifrado está ausente, es ambiguo o no está cubierto por estas reglas.",
                      "Obtener el cifrado exacto; no tratar AES o un dato desconocido como prueba suficiente.")
    if protocol == "WPA2/WPA3":
        return result("R03", "review", "Se declara modo de transición WPA2/WPA3; falta verificar qué negocian los clientes.",
                      "Revisar compatibilidad, autenticación y configuración efectiva de cada cliente.")
    return result("R04", "review", f"Se declara {protocol} con {cipher}; estos datos no bastan para aprobar la seguridad.",
                  "Verificar autenticación, firmware, PMF, WPS y política de contraseñas con evidencia adicional.")
