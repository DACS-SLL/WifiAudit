import json
import io
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
from unittest.mock import patch
from pathlib import Path

from motor_wifi.discovery import AuthorizationError, discover_authorized_networks, load_authorization
from motor_wifi.netsh import _decode_netsh_output, parse_netsh_networks
from motor_wifi.netsh import ScanUnavailableError, run_netsh_scan
from motor_wifi.cli import main
from motor_wifi.permissions import SubmissionError, submit_observations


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

    def test_decodes_utf8_netsh_labels_on_windows(self):
        decoded = _decode_netsh_output("Autenticación : WPA3-Personal\nSeñal : 88%".encode("utf-8"))
        self.assertIn("Autenticación", decoded)
        self.assertIn("Señal", decoded)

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

        observations = discover_authorized_networks(self.raw, allowed, "2026-11-16T22:00:00Z",
                                                    source="synthetic")
        self.assertEqual(1, len(observations))
        payload = observations[0].to_dict()
        self.assertEqual("lab-ap-01-radio-5g", payload["assetId"])
        self.assertNotIn("bssid", payload)
        self.assertNotIn("AJENA", json.dumps(payload))

    def test_does_not_fabricate_dbm_from_percent(self):
        authorization = [
            load_authorization(Path("examples/autorizacion-saneada.json"))[0]
        ]
        payload = discover_authorized_networks(self.raw, authorization, source="synthetic")[0].to_dict()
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

    def test_accepts_utf8_bom_written_by_windows_powershell(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            path.write_text(
                json.dumps(
                    {
                        "scope": "passiveDiscovery",
                        "confirmed": True,
                        "authorizedNetworks": [
                            {
                                "assetId": "lab-ap-01",
                                "ssid": "LABORATORIO-DEMO",
                                "bssid": "02:11:22:33:44:55",
                            }
                        ],
                    }
                ),
                encoding="utf-8-sig",
            )
            authorization = load_authorization(path)
        self.assertEqual("lab-ap-01", authorization[0].asset_id)

    def test_rejects_invalid_asset_id_and_json_root(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            path.write_text("[]", encoding="utf-8")
            with self.assertRaises(AuthorizationError):
                load_authorization(path)
            payload = json.loads(Path("examples/autorizacion-saneada.json").read_text(encoding="utf-8"))
            payload["authorizedNetworks"][0]["assetId"] = "id con espacios"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(AuthorizationError):
                load_authorization(path)

    def test_live_scan_is_blocked_before_netsh_without_permission_id(self):
        with patch.dict("os.environ", {"WIFIAUDIT_API_TOKEN": "test-token-with-at-least-32-characters"}), \
                patch("motor_wifi.cli.run_netsh_scan") as scan:
            result = main(["--authorization", "examples/autorizacion-saneada.json", "--scanner", "netsh"])
        self.assertEqual(2, result)
        scan.assert_not_called()

    def test_fixture_is_synthetic_and_deduplicated(self):
        allowed = load_authorization("examples/autorizacion-saneada.json")
        records = discover_authorized_networks(self.raw + self.raw, allowed, source="synthetic")
        self.assertEqual(1, len(records))
        payload = records[0].to_dict()
        self.assertEqual("synthetic", payload["source"])
        self.assertNotIn("passiveAuthorizationId", payload)

    def test_detected_payload_carries_permission_for_backend(self):
        allowed = load_authorization("examples/autorizacion-saneada.json")
        authorized = [replace(allowed[0], passive_authorization_id="synthetic-permission-id")]
        payload = discover_authorized_networks(self.raw, authorized, source="detected")[0].to_dict()
        self.assertEqual("synthetic-permission-id", payload["passiveAuthorizationId"])
        self.assertEqual("detected", payload["source"])
        self.assertNotIn("createdAt", payload)

    def test_scan_error_does_not_expose_raw_network_names(self):
        with patch("motor_wifi.netsh.subprocess.run") as command:
            command.return_value.returncode = 1
            command.return_value.stdout = "SSID 1 : RED-AJENA"
            command.return_value.stderr = ""
            with self.assertRaises(ScanUnavailableError) as caught:
                run_netsh_scan()
        self.assertNotIn("RED-AJENA", str(caught.exception))

    def test_real_cli_submits_after_preflight_and_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            payload = json.loads(Path("examples/autorizacion-saneada.json").read_text(encoding="utf-8"))
            payload["authorizedNetworks"][0]["passiveAuthorizationId"] = "synthetic-permission-id"
            path.write_text(json.dumps(payload), encoding="utf-8")
            order = []
            with patch("motor_wifi.cli.check_live_permissions", side_effect=lambda *_: order.append("permit")), \
                    patch("motor_wifi.cli.run_netsh_scan", side_effect=lambda: (order.append("scan"), SPANISH_SAMPLE)[1]), \
                    patch("motor_wifi.cli.submit_observations", side_effect=lambda items, _: (order.append("save"), [{"assetId": items[0].asset_id}])[1]):
                with redirect_stdout(io.StringIO()):
                    result = main(["--authorization", str(path), "--scanner", "netsh"])
        self.assertEqual(0, result)
        self.assertEqual(["permit", "scan", "save"], order)

    def test_submission_posts_contract_payload_and_hides_permission_id(self):
        authorized = [replace(load_authorization("examples/autorizacion-saneada.json")[0],
                              passive_authorization_id="synthetic-permission-id")]
        observation = discover_authorized_networks(self.raw, authorized, source="detected")[0]
        response_body = {**observation.to_dict(), "createdAt": "2026-11-19T15:01:00Z"}

        class Response(io.BytesIO):
            status = 201

        response = Response(json.dumps(response_body).encode("utf-8"))
        with patch.dict("os.environ", {"WIFIAUDIT_API_TOKEN": "test-token-with-at-least-32-characters"}), \
                patch("motor_wifi.permissions.build_opener") as build:
            build.return_value.open.return_value = response
            saved = submit_observations([observation], "http://127.0.0.1:8000/api/v1")
            request = build.return_value.open.call_args.args[0]
        self.assertEqual("POST", request.get_method())
        self.assertEqual("http://127.0.0.1:8000/api/v1/networks", request.full_url)
        self.assertEqual("synthetic-permission-id", json.loads(request.data)["passiveAuthorizationId"])
        self.assertNotIn("passiveAuthorizationId", saved[0])

    def test_submission_failure_does_not_print_unconfirmed_observation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            payload = json.loads(Path("examples/autorizacion-saneada.json").read_text(encoding="utf-8"))
            payload["authorizedNetworks"][0]["passiveAuthorizationId"] = "synthetic-permission-id"
            path.write_text(json.dumps(payload), encoding="utf-8")
            output, errors = io.StringIO(), io.StringIO()
            with patch("motor_wifi.cli.check_live_permissions"), \
                    patch("motor_wifi.cli.run_netsh_scan", return_value=SPANISH_SAMPLE), \
                    patch("motor_wifi.cli.submit_observations", side_effect=SubmissionError("falló")), \
                    redirect_stdout(output), redirect_stderr(errors):
                result = main(["--authorization", str(path), "--scanner", "netsh"])
        self.assertEqual(3, result)
        self.assertEqual("", output.getvalue())
        self.assertIn("falló", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
