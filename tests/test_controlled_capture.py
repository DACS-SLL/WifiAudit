import io
import json
import subprocess
from datetime import datetime, timedelta, timezone
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from motor_wifi.controlled_capture import (
    ActiveCaptureError, BackendCapturePermissionValidator, CaptureArtifact,
    CaptureCancelled, CaptureProviderError, CaptureRequest, CaptureTimedOut,
    CaptureValidationError,
    CompatibilityReport, ControlledCaptureService, DumpcapEapolProvider,
    PrivateEvidenceStore, TsharkEapolAnalyzer, count_pcapng_packets,
    validate_capture_artifact,
)
from motor_wifi.discovery import AuthorizationError


TOKEN = "test-only-token-with-at-least-32-characters"
START = datetime(2026, 11, 24, 15, tzinfo=timezone.utc)


def pcapng_with_packets(count=4):
    section = bytes.fromhex("0a0d0d0a1c0000004d3c2b1a01000000ffffffffffffffff1c000000")
    packet = bytes.fromhex("060000001c000000000000000000000000000000000000001c000000")
    return section + packet * count


class AllowPermission:
    def check(self, request):
        return None


class DenyPermission:
    def check(self, request):
        raise AuthorizationError("synthetic denial")


class FakeProvider:
    def __init__(self, mode="success", compatible=True):
        self.mode = mode
        self.compatible = compatible
        self.capture_calls = 0

    def compatibility(self):
        return CompatibilityReport(
            self.compatible, "syntheticTestProvider", "synthetic",
            None if self.compatible else "equipmentIncompatible",
        )

    def capture(self, request, destination, cancel: Event):
        self.capture_calls += 1
        if self.mode == "fail":
            raise CaptureProviderError("syntheticFailure")
        if self.mode == "timeout":
            raise CaptureTimedOut("syntheticTimeout")
        if self.mode == "cancel":
            while not cancel.wait(0.01):
                pass
            raise CaptureCancelled("syntheticCancel")
        if self.mode == "singleEapol":
            sequence = ((1, 10),)
        elif self.mode == "mixedReplay":
            sequence = ((1, 10), (2, 20), (3, 30), (4, 40))
        else:
            sequence = ((1, 10), (2, 10), (3, 11), (4, 11))
        messages = frozenset(message for message, _ in sequence)
        packet_count = len(sequence)
        destination.write_bytes(pcapng_with_packets(packet_count))
        return CaptureArtifact(
            destination,
            packet_count,
            "another-radio" if self.mode == "wrongBinding" else request.asset_id,
            request.client_ref,
            request.session_id,
            request.authentication_criterion,
            messages,
            sequence,
        )


class BlockingStore(PrivateEvidenceStore):
    def __init__(self, path):
        super().__init__(path)
        self.manifest_written = Event()
        self.release = Event()

    def record(self, request, artifact):
        reference = super().record(request, artifact)
        self.manifest_written.set()
        assert self.release.wait(2)
        return reference


class LocalOpener:
    def __init__(self, client):
        self.client = client

    def open(self, request, timeout):
        response = self.client.request(
            request.get_method(), request.full_url,
            headers=dict(request.header_items()), content=request.data,
        )
        payload = io.BytesIO(response.content)
        payload.status = response.status_code
        return payload


def capture_request(asset="lab-radio-01", permission="capture-permission-01", retention=24):
    return CaptureRequest(
        asset_id=asset,
        authorization_id=permission,
        client_ref="client-local-01",
        session_id="session-ep4-01",
        radio_bssid="02:00:00:00:00:01",
        client_mac="02:00:00:00:00:02",
        timeout_seconds=10,
        retention_hours=retention,
    )


def service(path, validator=None, **changes):
    return ControlledCaptureService(
        PrivateEvidenceStore(path), validator or AllowPermission(),
        purge_interval_seconds=changes.get("purge_interval_seconds", 300),
        permission_recheck_seconds=changes.get("permission_recheck_seconds", 1),
    )


def test_completed_capture_has_private_manifest_and_sanitized_public_result(tmp_path):
    with service(tmp_path) as capture:
        result = capture.wait(capture.start(capture_request(), FakeProvider()), 2)
    assert result["status"] == "completed"
    assert result["evidence"]["packetCount"] == 4
    assert result["evidence"]["authenticationCriterion"] == "eapolFourWayHandshake"
    assert "client-local-01" not in str(result)
    assert "session-ep4-01" not in str(result)
    manifest = next(tmp_path.glob("*.json")).read_text(encoding="utf-8")
    assert "client-local-01" in manifest and "session-ep4-01" in manifest
    assert '"eapolMessageNumbers": [' in manifest


@pytest.mark.parametrize("mode,status,error", [
    ("fail", "failed", "captureFailed"),
    ("timeout", "timedOut", "captureTimedOut"),
    ("singleEapol", "failed", "emptyOrInvalidEvidence"),
    ("mixedReplay", "failed", "emptyOrInvalidEvidence"),
    ("wrongBinding", "failed", "emptyOrInvalidEvidence"),
])
def test_invalid_failure_and_timeout_never_report_success(tmp_path, mode, status, error):
    with service(tmp_path) as capture:
        result = capture.wait(capture.start(capture_request(), FakeProvider(mode)), 2)
    assert result["status"] == status
    assert result["errorCode"] == error
    assert result["evidence"] is None
    assert not list(tmp_path.glob("*.pcapng"))
    assert not list(tmp_path.glob("*.json"))


def test_cancellation_is_acknowledged_and_idempotent(tmp_path):
    with service(tmp_path) as capture:
        job_id = capture.start(capture_request(), FakeProvider("cancel"))
        for _ in range(100):
            if capture.get(job_id)["status"] == "running":
                break
            sleep(0.005)
        assert capture.cancel(job_id)["status"] == "cancelRequested"
        assert capture.wait(job_id, 2)["status"] == "cancelled"
        assert capture.cancel(job_id)["status"] == "cancelled"


def test_cancellation_during_manifest_save_removes_reference_and_artifact(tmp_path):
    store = BlockingStore(tmp_path)
    with ControlledCaptureService(store, AllowPermission(), purge_interval_seconds=300) as capture:
        job_id = capture.start(capture_request(), FakeProvider())
        assert store.manifest_written.wait(2)
        assert capture.cancel(job_id)["status"] == "cancelRequested"
        store.release.set()
        result = capture.wait(job_id, 2)
    assert result["status"] == "cancelled"
    assert result["errorCode"] is None
    assert result["evidence"] is None
    assert not list(tmp_path.iterdir())


def test_permission_and_compatibility_fail_before_capture(tmp_path):
    denied_provider = FakeProvider()
    with service(tmp_path / "denied", DenyPermission()) as denied_service:
        denied = denied_service.wait(denied_service.start(capture_request(), denied_provider), 2)
    incompatible_provider = FakeProvider(compatible=False)
    with service(tmp_path / "incompatible") as incompatible_service:
        incompatible = incompatible_service.wait(
            incompatible_service.start(capture_request("lab-radio-02"), incompatible_provider), 2
        )
    assert denied["errorCode"] == "authorizationInvalid"
    assert incompatible["errorCode"] == "equipmentIncompatible"
    assert denied["status"] == incompatible["status"] == "failed"
    assert denied_provider.capture_calls == incompatible_provider.capture_calls == 0


def test_backend_permission_is_checked_before_provider_and_honors_revocation(tmp_path):
    app = create_app(tmp_path / "api.db", TOKEN)
    headers = {"Authorization": f"Bearer {TOKEN}"}
    with TestClient(app, headers=headers) as client:
        observation = {
            "assetId": "lab-radio-01", "ssid": "Laboratorio sintético",
            "observedAt": START.isoformat(), "source": "synthetic",
        }
        assert client.post("/api/v1/networks", json=observation).status_code == 201
        response = client.post("/api/v1/authorizations", json={
            "assetId": "lab-radio-01", "confirmed": True,
            "actorName": "Operador sintético", "scope": "controlledCapture",
        })
        assert response.status_code == 201
        permission = response.json()["id"]
        provider = FakeProvider()
        validator = BackendCapturePermissionValidator()
        with patch.dict("os.environ", {"WIFIAUDIT_API_TOKEN": TOKEN}), \
                patch("motor_wifi.permissions.build_opener", return_value=LocalOpener(client)), \
                ControlledCaptureService(
                    PrivateEvidenceStore(tmp_path / "private"), validator,
                    purge_interval_seconds=300,
                ) as capture:
            valid = capture.wait(capture.start(capture_request(permission=permission), provider), 2)
            assert client.post(f"/api/v1/authorizations/{permission}/revoke").status_code == 200
            revoked = capture.wait(capture.start(capture_request(permission=permission), provider), 2)
    assert valid["status"] == "completed"
    assert revoked["status"] == "failed" and revoked["errorCode"] == "authorizationInvalid"
    assert provider.capture_calls == 1


def test_backend_revocation_during_capture_cancels_and_removes_partial_evidence(tmp_path):
    app = create_app(tmp_path / "api.db", TOKEN)
    headers = {"Authorization": f"Bearer {TOKEN}"}
    with TestClient(app, headers=headers) as client:
        assert client.post("/api/v1/networks", json={
            "assetId": "lab-radio-01", "ssid": "Laboratorio sintético",
            "observedAt": START.isoformat(), "source": "synthetic",
        }).status_code == 201
        permission = client.post("/api/v1/authorizations", json={
            "assetId": "lab-radio-01", "confirmed": True,
            "actorName": "Operador sintético", "scope": "controlledCapture",
        }).json()["id"]
        provider = FakeProvider("cancel")
        with patch.dict("os.environ", {"WIFIAUDIT_API_TOKEN": TOKEN}), \
                patch("motor_wifi.permissions.build_opener", return_value=LocalOpener(client)), \
                ControlledCaptureService(
                    PrivateEvidenceStore(tmp_path / "private"),
                    BackendCapturePermissionValidator(),
                    purge_interval_seconds=300,
                    permission_recheck_seconds=0.01,
                ) as capture:
            job_id = capture.start(capture_request(permission=permission), provider)
            for _ in range(100):
                if capture.get(job_id)["status"] == "running":
                    break
                sleep(0.005)
            assert client.post(f"/api/v1/authorizations/{permission}/revoke").status_code == 200
            result = capture.wait(job_id, 2)
    assert result["status"] == "cancelled"
    assert result["errorCode"] == "authorizationRevoked"
    assert result["evidence"] is None
    assert not list((tmp_path / "private").iterdir())


def test_tshark_rejects_messages_from_different_replay_counter_groups(tmp_path):
    def packet(message, counter):
        return {"_source": {"layers": {
            "wlan.ra": "02:00:00:00:00:01",
            "wlan.ta": "02:00:00:00:00:02",
            "wlan_rsna_eapol.keydes.msgnr": str(message),
            "wlan_rsna_eapol.keydes.replay_counter": str(counter),
        }}}

    analyzer = TsharkEapolAnalyzer("definitely-missing-tshark")
    analyzer.executable = "tshark"
    completed = subprocess.CompletedProcess(
        args=[], returncode=0,
        stdout=json.dumps([packet(1, 10), packet(2, 20), packet(3, 30), packet(4, 40)]).encode(),
    )
    with patch("motor_wifi.controlled_capture.subprocess.run", return_value=completed):
        artifact = analyzer.analyze(capture_request(), tmp_path / "capture.pcapng")
    with pytest.raises(CaptureValidationError):
        validate_capture_artifact(capture_request(), artifact)
    assert analyzer.diagnostics == {
        "eapolFrames": 4, "matchingFrames": 4, "parsedFrames": 4,
        "messageNumbers": [1, 2, 3, 4], "integrity": "secuenciaNoCoherente",
    }
    assert "02:00:00" not in str(analyzer.diagnostics)


def test_tshark_diagnostics_separate_unrelated_and_incomplete_frames(tmp_path):
    packets = [
        {"_source": {"layers": {
            "wlan.ra": "02:00:00:00:00:09",
            "wlan.ta": "02:00:00:00:00:08",
            "wlan_rsna_eapol.keydes.msgnr": "1",
            "wlan_rsna_eapol.keydes.replay_counter": "10",
        }}},
        {"_source": {"layers": {
            "wlan.ra": "02:00:00:00:00:01",
            "wlan.ta": "02:00:00:00:00:02",
            "wlan_rsna_eapol.keydes.msgnr": "1",
            "wlan_rsna_eapol.keydes.replay_counter": "10",
        }}},
        {"_source": {"layers": {
            "wlan.ra": "02:00:00:00:00:01",
            "wlan.ta": "02:00:00:00:00:02",
            "wlan_rsna_eapol.keydes.msgnr": "2",
        }}},
    ]
    analyzer = TsharkEapolAnalyzer("definitely-missing-tshark")
    analyzer.executable = "tshark"
    completed = subprocess.CompletedProcess(args=[], returncode=0,
                                            stdout=json.dumps(packets).encode())
    with patch("motor_wifi.controlled_capture.subprocess.run", return_value=completed):
        analyzer.analyze(capture_request(), tmp_path / "capture.pcapng")
    assert analyzer.diagnostics == {
        "eapolFrames": 3, "matchingFrames": 2, "parsedFrames": 1,
        "messageNumbers": [1], "integrity": "menosDeCuatroMensajesValidos",
    }


def test_only_one_active_job_per_asset(tmp_path):
    with service(tmp_path) as capture:
        first = capture.start(capture_request(), FakeProvider("cancel"))
        with pytest.raises(ActiveCaptureError):
            capture.start(capture_request(), FakeProvider())
        capture.cancel(first)
        capture.wait(first, 2)


def test_scheduler_purges_expired_evidence_without_manual_call(tmp_path):
    clock = [START]
    store = PrivateEvidenceStore(tmp_path, clock=lambda: clock[0])
    with ControlledCaptureService(store, AllowPermission(), purge_interval_seconds=0.01) as capture:
        result = capture.wait(capture.start(capture_request(retention=1), FakeProvider()), 2)
        assert result["status"] == "completed" and list(tmp_path.iterdir())
        clock[0] += timedelta(hours=1, seconds=1)
        deadline = monotonic() + 2
        while list(tmp_path.iterdir()) and monotonic() < deadline:
            sleep(0.01)
    assert not list(tmp_path.iterdir())


def test_dumpcap_probe_reports_missing_tool_without_running_capture():
    provider = DumpcapEapolProvider("Wi-Fi", executable="definitely-missing-dumpcap")
    assert provider.compatibility().compatible is False
    assert provider.compatibility().reason_code == "captureToolUnavailable"


def test_pcapng_packet_counter_rejects_empty_or_truncated_data():
    assert count_pcapng_packets(pcapng_with_packets(4)) == 4
    with pytest.raises(Exception):
        count_pcapng_packets(b"")


def test_managed_mode_uses_ethertype_filter_and_monitor_mode_omits_it():
    managed = DumpcapEapolProvider("wlp2s0", link_mode="managed")
    monitor = DumpcapEapolProvider("mon0", link_mode="monitor")
    assert managed.capture_filter == "ether proto 0x888e"
    assert monitor.capture_filter == ""


def test_invalid_link_mode_is_rejected():
    with pytest.raises(CaptureValidationError):
        DumpcapEapolProvider("mon0", link_mode="promiscuous")


def test_provider_diagnosis_names_first_failing_stage():
    diagnose = DumpcapEapolProvider._diagnose
    assert diagnose(0, {}) == "sinPaquetesCapturados"
    assert diagnose(12, {"eapolFrames": 0}) == "sinTramasEapol"
    assert diagnose(12, {"eapolFrames": 5, "matchingFrames": 0}) == "sinTramasDelParAutorizado"
    assert diagnose(12, {"eapolFrames": 5, "matchingFrames": 3, "parsedFrames": 2}) == "intercambioIncompleto"
    assert diagnose(12, {"eapolFrames": 5, "matchingFrames": 4, "parsedFrames": 4,
                         "integrity": "intercambioCompleto"}) == "intercambioCompleto"
