import json
import tempfile
import unittest
from pathlib import Path

from motor_wifi.discovery import AuthorizationError, discover_authorized_networks, load_authorization
from motor_wifi.netsh import parse_netsh_networks


SPANISH_SAMPLE = """
SSID 1 : LABORATORIO-DEMO
    Autenticación : WPA3-Personal
    Cifrado : CCMP
    BSSID 1 : 02:11:22:33:44:55
         Señal : 74%
         Tipo de radio : 802.11ax
         Canal : 36
SSID 2 : AJENA
    Autenticación : Abierta
    Cifrado : Ninguno
    BSSID 1 : 02:aa:bb:cc:dd:ee
         Señal : 40%
         Tipo de radio : 802.11n
         Canal : 6
"""


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.raw = parse_netsh_networks(SPANISH_SAMPLE)

    def test_parses_protocol_parameters_and_units(self):
        network = self.raw[0]
        self.assertEqual("802.11ax", network.wifi_standard)
        self.assertEqual("WPA3", network.security_protocol)
        self.assertEqual("PERSONAL", network.authentication)
        self.assertEqual("CCMP", network.cipher)
        self.assertEqual(36, network.channel)
        self.assertEqual(74, network.signal_percent)

    def test_filters_unauthorized_before_serialization(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            path.write_text(
                json.dumps(
                    {
                        "scope": "passiveDiscovery",
                        "confirmed": True,
                        "authorizedNetworks": [
                            {
                                "assetId": "lab-ap-01-radio-5g",
                                "ssid": "LABORATORIO-DEMO",
                                "bssid": "02:11:22:33:44:55",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            allowed = load_authorization(path)

        observations = discover_authorized_networks(self.raw, allowed, "2026-11-16T22:00:00Z")
        self.assertEqual(1, len(observations))
        payload = observations[0].to_dict()
        self.assertEqual("lab-ap-01-radio-5g", payload["assetId"])
        self.assertNotIn("bssid", payload)
        self.assertNotIn("AJENA", json.dumps(payload))

    def test_does_not_fabricate_dbm_from_percent(self):
        authorization = [
            load_authorization(Path("examples/autorizacion-saneada.json"))[0]
        ]
        payload = discover_authorized_networks(self.raw, authorization)[0].to_dict()
        self.assertEqual(74, payload["signalPercent"])
        self.assertIsNone(payload["signalDbm"])

    def test_rejects_wrong_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            path.write_text('{"scope":"configurationAssessment","authorizedNetworks":[]}', encoding="utf-8")
            with self.assertRaises(AuthorizationError):
                load_authorization(path)

    def test_parses_english_output(self):
        output = """
SSID 1 : LAB-ENGLISH
    Authentication : WPA2-Personal
    Encryption : CCMP
    BSSID 1 : 02:00:00:00:00:01
         Signal : 63%
         Radio type : 802.11ac
         Channel : 44
"""
        network = parse_netsh_networks(output)[0]
        self.assertEqual("WPA2", network.security_protocol)
        self.assertEqual("802.11ac", network.wifi_standard)
        self.assertEqual(44, network.channel)
        self.assertEqual(63, network.signal_percent)

    def test_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            path.write_text(
                json.dumps(
                    {
                        "scope": "passiveDiscovery",
                        "confirmed": False,
                        "authorizedNetworks": [
                            {
                                "assetId": "lab-ap-01",
                                "ssid": "LABORATORIO-DEMO",
                                "bssid": "02:11:22:33:44:55",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(AuthorizationError):
                load_authorization(path)


if __name__ == "__main__":
    unittest.main()
