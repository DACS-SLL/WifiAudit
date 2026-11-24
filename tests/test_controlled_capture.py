from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from time import sleep

import pytest

from motor_wifi.controlled_capture import (
    ActiveCaptureError, CaptureArtifact, CaptureCancelled, CaptureProviderError,
    CaptureRequest, CaptureTimedOut, CompatibilityReport, ControlledCaptureService,
    DumpcapEapolProvider, PrivateEvidenceStore, count_pcapng_packets,
)


def pcapng_with_packets(count=1):
    section = bytes.fromhex("0a0d0d0a1c0000004d3c2b1a01000000ffffffffffffffff1c000000")
    packet = bytes.fromhex("060000001c000000000000000000000000000000000000001c000000")
    return section + packet * count


class FakeProvider:
    def __init__(self, mode="success", compatible=True):
        self.mode = mode
        self.compatible = compatible

    def compatibility(self):
        return CompatibilityReport(
            self.compatible, "syntheticTestProvider", "synthetic",
            None if self.compatible else "equipmentIncompatible",
        )

    def capture(self, request, destination, cancel: Event):
        if self.mode == "fail":
            raise CaptureProviderError("syntheticFailure")
        if self.mode == "timeout":
            raise CaptureTimedOut("syntheticTimeout")
        if self.mode == "cancel":
            while not cancel.wait(0.01):
                pass
            raise CaptureCancelled("syntheticCancel")
        destination.write_bytes(pcapng_with_packets(0 if self.mode == "empty" else 2))
        return CaptureArtifact(destination, 0 if self.mode == "empty" else 2, self.mode != "empty")


def request(asset="lab-radio-01", retention=24):
    return CaptureRequest(asset, "client-local-01", "session-ep4-01", 10, retention)


def test_completed_capture_has_private_manifest_and_sanitized_public_result(tmp_path):
    store = PrivateEvidenceStore(tmp_path)
    service = ControlledCaptureService(store)
    job_id = service.start(request(), FakeProvider(), lambda _: True)
    result = service.wait(job_id, 2)
    assert result["status"] == "completed"
    assert result["evidence"]["packetCount"] == 2
    assert "client-local-01" not in str(result)
    assert "session-ep4-01" not in str(result)
    manifest = next(tmp_path.glob("*.json")).read_text(encoding="utf-8")
    assert "client-local-01" in manifest and "session-ep4-01" in manifest


@pytest.mark.parametrize("mode,status,error", [
    ("empty", "failed", "emptyOrInvalidEvidence"),
    ("fail", "failed", "captureFailed"),
    ("timeout", "timedOut", "captureTimedOut"),
])
def test_empty_failure_and_timeout_never_report_success(tmp_path, mode, status, error):
    service = ControlledCaptureService(PrivateEvidenceStore(tmp_path))
    result = service.wait(service.start(request(), FakeProvider(mode), lambda _: True), 2)
    assert result["status"] == status
    assert result["errorCode"] == error
    assert result["evidence"] is None
    assert not list(tmp_path.glob("*.pcapng"))


def test_cancellation_is_acknowledged_and_idempotent(tmp_path):
    service = ControlledCaptureService(PrivateEvidenceStore(tmp_path))
    job_id = service.start(request(), FakeProvider("cancel"), lambda _: True)
    for _ in range(100):
        if service.get(job_id)["status"] == "running":
            break
        sleep(0.005)
    assert service.cancel(job_id)["status"] == "cancelRequested"
    assert service.wait(job_id, 2)["status"] == "cancelled"
    assert service.cancel(job_id)["status"] == "cancelled"


def test_permission_and_compatibility_fail_before_capture(tmp_path):
    store = PrivateEvidenceStore(tmp_path)
    service = ControlledCaptureService(store)
    denied = service.wait(service.start(request(), FakeProvider(), lambda _: False), 2)
    incompatible = service.wait(service.start(
        request("lab-radio-02"), FakeProvider(compatible=False), lambda _: True
    ), 2)
    assert denied["errorCode"] == "authorizationInvalid"
    assert incompatible["errorCode"] == "equipmentIncompatible"
    assert denied["status"] == incompatible["status"] == "failed"


def test_only_one_active_job_per_asset(tmp_path):
    service = ControlledCaptureService(PrivateEvidenceStore(tmp_path))
    first = service.start(request(), FakeProvider("cancel"), lambda _: True)
    with pytest.raises(ActiveCaptureError):
        service.start(request(), FakeProvider(), lambda _: True)
    service.cancel(first)
    service.wait(first, 2)


def test_retention_purges_raw_evidence_and_private_reference(tmp_path):
    store = PrivateEvidenceStore(tmp_path)
    service = ControlledCaptureService(store)
    result = service.wait(service.start(request(retention=1), FakeProvider(), lambda _: True), 2)
    expires = datetime.fromisoformat(result["evidence"]["expiresAt"])
    assert store.purge_expired(expires - timedelta(seconds=1)) == 0
    assert store.purge_expired(expires + timedelta(seconds=1)) == 1
    assert not list(tmp_path.iterdir())


def test_dumpcap_probe_reports_missing_tool_without_running_capture():
    provider = DumpcapEapolProvider("Wi-Fi", executable="definitely-missing-dumpcap")
    assert provider.compatibility().compatible is False
    assert provider.compatibility().reason_code == "captureToolUnavailable"


def test_pcapng_packet_counter_rejects_empty_or_truncated_data():
    assert count_pcapng_packets(pcapng_with_packets(2)) == 2
    with pytest.raises(Exception):
        count_pcapng_packets(b"")
