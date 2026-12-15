"""Escáner de descubrimiento en Linux (nmcli): parser y conexión con el CLI del motor."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from motor_wifi.cli import main
from motor_wifi.nmcli import _split_terse, parse_nmcli_networks


# Salida del modo terso de nmcli (-t): los dos puntos dentro del BSSID van escapados como \:
NMCLI_SAMPLE = (
    "LABORATORIO-DEMO:02\\:11\\:22\\:33\\:44\\:55:36:74:WPA2\n"
    "RED-ABIERTA:02\\:aa\\:bb\\:cc\\:dd\\:ee:6:40:\n"
    "TRANSICION:02\\:99\\:88\\:77\\:66\\:55:11:55:WPA2 WPA3\n"
)


class NmcliParserTests(unittest.TestCase):
    def test_splits_escaped_colons(self):
        self.assertEqual(_split_terse("A:AA\\:BB\\:CC:6:50:WPA2"), ["A", "AA:BB:CC", "6", "50", "WPA2"])

    def test_parses_fields_and_normalizes_bssid(self):
        networks = parse_nmcli_networks(NMCLI_SAMPLE)
        self.assertEqual(3, len(networks))
        first = networks[0]
        self.assertEqual("LABORATORIO-DEMO", first.ssid)
        self.assertEqual("02:11:22:33:44:55", first.bssid)
        self.assertEqual("WPA2", first.security_protocol)
        self.assertEqual(36, first.channel)
        self.assertEqual(74, first.signal_percent)
        self.assertIsNone(first.cipher)  # nmcli no entrega el cifrado exacto

    def test_open_network_maps_to_open(self):
        self.assertEqual("OPEN", parse_nmcli_networks(NMCLI_SAMPLE)[1].security_protocol)

    def test_transition_maps_to_wpa2_wpa3(self):
        self.assertEqual("WPA2/WPA3", parse_nmcli_networks(NMCLI_SAMPLE)[2].security_protocol)

    def test_skips_hidden_ssid(self):
        self.assertEqual([], parse_nmcli_networks("--:02\\:11\\:22\\:33\\:44\\:55:6:50:WPA2\n"))


class NmcliCliTests(unittest.TestCase):
    def test_cli_uses_nmcli_parser_with_input(self):
        with tempfile.TemporaryDirectory() as directory:
            scan = Path(directory) / "scan.txt"
            scan.write_text(NMCLI_SAMPLE, encoding="utf-8")
            auth = Path(directory) / "authorization.json"
            auth.write_text(json.dumps({
                "scope": "passiveDiscovery", "confirmed": True,
                "authorizedNetworks": [
                    {"assetId": "lab-5g", "ssid": "LABORATORIO-DEMO", "bssid": "02:11:22:33:44:55"},
                ],
            }), encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(["--authorization", str(auth), "--input", str(scan), "--scanner", "nmcli"])
            self.assertEqual(0, code)
            payload = json.loads(buffer.getvalue())
            self.assertEqual(1, len(payload))
            self.assertEqual("lab-5g", payload[0]["assetId"])
            self.assertNotIn("RED-ABIERTA", buffer.getvalue())  # radios no autorizados no se incluyen


if __name__ == "__main__":
    unittest.main()
