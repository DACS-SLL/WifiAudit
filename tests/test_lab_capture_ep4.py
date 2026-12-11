"""Guardas del ejecutor presencial; no usan radio ni capturan paquetes."""

from subprocess import CompletedProcess
from unittest.mock import patch

import pytest

from scripts.lab_capture_ep4 import LabError, execute, main, radio_info


def _result(args, output, code=0):
    return CompletedProcess(args, code, stdout=output, stderr="")


def test_preflight_rejects_managed_interface_before_capture():
    with patch("scripts.lab_capture_ep4.shutil.which", return_value="/usr/bin/tool"), \
            patch("scripts.lab_capture_ep4.subprocess.run", return_value=_result([], "type managed\nchannel 6")) as run:
        with pytest.raises(LabError, match="modo monitor"):
            radio_info("wlp2s0", 6)
    assert run.call_count == 1


def test_preflight_rejects_wrong_channel_before_dumpcap():
    with patch("scripts.lab_capture_ep4.shutil.which", return_value="/usr/bin/tool"), \
            patch("scripts.lab_capture_ep4.subprocess.run", return_value=_result([], "type monitor\nchannel 11")) as run:
        with pytest.raises(LabError, match="canal"):
            radio_info("mon0", 6)
    assert run.call_count == 1


def test_preflight_reports_missing_channel_separately():
    with patch("scripts.lab_capture_ep4.shutil.which", return_value="/usr/bin/tool"), \
            patch("scripts.lab_capture_ep4.subprocess.run",
                  return_value=_result([], "type monitor\n")) as run:
        with pytest.raises(LabError, match="no informa un canal"):
            radio_info("mon0", 6)
    assert run.call_count == 1


def test_preflight_rejects_ethernet_link_type():
    responses = [_result([], "type monitor\nchannel 6"), _result([], "EN10MB (Ethernet)")]
    with patch("scripts.lab_capture_ep4.shutil.which", return_value="/usr/bin/tool"), \
            patch("scripts.lab_capture_ep4.subprocess.run", side_effect=responses):
        with pytest.raises(LabError, match="802.11"):
            radio_info("mon0", 6)


def test_default_command_never_starts_capture(capsys):
    with patch("scripts.lab_capture_ep4.radio_info") as check, \
            patch("scripts.lab_capture_ep4.execute") as execute:
        assert main(["--interface", "mon0", "--channel", "6"]) == 0
    check.assert_called_once_with("mon0", 6, "monitor")
    execute.assert_not_called()
    assert "no se capturó tráfico" in capsys.readouterr().out


def test_managed_mode_accepts_client_interface_with_ethernet_frames():
    responses = [_result([], "type managed\nchannel 6"), _result([], "EN10MB (Ethernet)")]
    with patch("scripts.lab_capture_ep4.shutil.which", return_value="/usr/bin/tool"), \
            patch("scripts.lab_capture_ep4.subprocess.run", side_effect=responses):
        radio_info("wlp2s0", 6, mode="managed")  # No debe lanzar error.


def test_managed_mode_rejects_monitor_interface():
    with patch("scripts.lab_capture_ep4.shutil.which", return_value="/usr/bin/tool"), \
            patch("scripts.lab_capture_ep4.subprocess.run", return_value=_result([], "type monitor\nchannel 6")) as run:
        with pytest.raises(LabError, match="gestionado"):
            radio_info("mon0", 6, mode="managed")
    assert run.call_count == 1


def test_managed_mode_requires_ethernet_link_type():
    responses = [_result([], "type managed\nchannel 6"), _result([], "IEEE 802.11 plus radiotap")]
    with patch("scripts.lab_capture_ep4.shutil.which", return_value="/usr/bin/tool"), \
            patch("scripts.lab_capture_ep4.subprocess.run", side_effect=responses):
        with pytest.raises(LabError, match="Ethernet"):
            radio_info("wlp2s0", 6, mode="managed")


def test_mode_argument_is_passed_to_preflight():
    with patch("scripts.lab_capture_ep4.radio_info") as check, \
            patch("scripts.lab_capture_ep4.execute"):
        assert main(["--interface", "wlp2s0", "--channel", "36", "--mode", "managed"]) == 0
    check.assert_called_once_with("wlp2s0", 36, "managed")


def test_local_backend_grants_permission_without_exposing_private_inputs(capsys):
    values = {
        "asset": "router-sintetico-01", "ssid": "SSID privado de prueba",
        "actor": "Operador de prueba", "radio": "02:00:00:00:00:01",
        "client": "02:00:00:00:00:02",
    }

    class PermissionOnlyService:
        def __init__(self, store, validator):
            self.validator = validator

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def start(self, request, provider):
            self.validator.check(request)  # Consulta HTTP real al backend temporal.
            return "job-sintetico"

        def wait(self, job, timeout):
            return {"status": "completed", "assetId": values["asset"]}

    with patch("scripts.lab_capture_ep4.radio_info"), \
            patch("scripts.lab_capture_ep4._read_private_inputs", return_value=values), \
            patch("scripts.lab_capture_ep4.DumpcapEapolProvider"), \
            patch("scripts.lab_capture_ep4.ControlledCaptureService", PermissionOnlyService):
        assert execute("mon0", 6, 1) == 0
    output = capsys.readouterr().out
    assert "job-sintetico" not in output
    assert values["ssid"] not in output
    assert values["radio"] not in output
    assert values["client"] not in output
