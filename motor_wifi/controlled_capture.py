"""Captura EAPOL controlada y acotada para un laboratorio autorizado.

El módulo no desconecta clientes, no inyecta tramas y no prueba credenciales.
La evidencia privada se conserva fuera de Git y nunca se incluye en el resultado público.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from threading import Event, Lock, Thread
from time import monotonic, sleep
from typing import Callable, Protocol
from uuid import uuid4
import json
import re
import shutil
import subprocess

from backend.controlled import JobStatus, next_job_status


MAX_CAPTURE_SECONDS = 10 * 60
MAX_RETENTION_HOURS = 7 * 24
DEFAULT_RETENTION_HOURS = 24
TERMINAL_STATES = {"completed", "cancelled", "timedOut", "failed"}


class CaptureValidationError(ValueError):
    pass


class ActiveCaptureError(RuntimeError):
    pass


class CaptureCancelled(RuntimeError):
    pass


class CaptureTimedOut(RuntimeError):
    pass


class CaptureProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class CompatibilityReport:
    compatible: bool
    provider: str
    capture_mode: str
    reason_code: str | None = None

    def to_public_dict(self):
        return {
            "compatible": self.compatible,
            "provider": self.provider,
            "captureMode": self.capture_mode,
            "reasonCode": self.reason_code,
        }


@dataclass(frozen=True)
class CaptureRequest:
    asset_id: str
    client_ref: str
    session_id: str
    timeout_seconds: int
    retention_hours: int = DEFAULT_RETENTION_HOURS

    def __post_init__(self):
        safe = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
        for label, value in (
            ("assetId", self.asset_id),
            ("clientRef", self.client_ref),
            ("sessionId", self.session_id),
        ):
            if not isinstance(value, str) or not safe.fullmatch(value):
                raise CaptureValidationError(f"{label} debe ser un identificador opaco válido.")
        if not isinstance(self.timeout_seconds, int) or not 1 <= self.timeout_seconds <= MAX_CAPTURE_SECONDS:
            raise CaptureValidationError("El límite debe estar entre 1 y 600 segundos.")
        if not isinstance(self.retention_hours, int) or not 1 <= self.retention_hours <= MAX_RETENTION_HOURS:
            raise CaptureValidationError("La retención debe estar entre 1 y 168 horas.")


@dataclass(frozen=True)
class CaptureArtifact:
    path: Path
    packet_count: int
    has_authentication_exchange: bool


@dataclass(frozen=True)
class EvidenceReference:
    reference_id: str
    sha256_hex: str
    byte_size: int
    packet_count: int
    captured_at: str
    expires_at: str

    def to_public_dict(self):
        return {
            "referenceId": self.reference_id,
            "sha256": self.sha256_hex,
            "byteSize": self.byte_size,
            "packetCount": self.packet_count,
            "capturedAt": self.captured_at,
            "expiresAt": self.expires_at,
        }


@dataclass
class CaptureJob:
    id: str
    request: CaptureRequest
    status: JobStatus = "pending"
    created_at: str = field(default_factory=lambda: utc_now().isoformat())
    started_at: str | None = None
    finished_at: str | None = None
    error_code: str | None = None
    evidence: EvidenceReference | None = None

    def to_public_dict(self):
        return {
            "id": self.id,
            "assetId": self.request.asset_id,
            "operation": "controlledCapture",
            "status": self.status,
            "createdAt": self.created_at,
            "startedAt": self.started_at,
            "finishedAt": self.finished_at,
            "timeoutSeconds": self.request.timeout_seconds,
            "errorCode": self.error_code,
            "evidence": None if self.evidence is None else self.evidence.to_public_dict(),
        }


class CaptureProvider(Protocol):
    def compatibility(self) -> CompatibilityReport: ...

    def capture(self, request: CaptureRequest, destination: Path, cancel: Event) -> CaptureArtifact: ...


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def count_pcapng_packets(data: bytes) -> int:
    """Cuenta bloques de paquetes sin interpretar ni exponer su contenido."""

    if len(data) < 12 or data[:4] != b"\x0a\x0d\x0d\x0a":
        raise CaptureValidationError("La evidencia no es un archivo pcapng válido.")
    if data[8:12] == b"\x1a\x2b\x3c\x4d":
        byteorder = "big"
    elif data[8:12] == b"\x4d\x3c\x2b\x1a":
        byteorder = "little"
    else:
        raise CaptureValidationError("La evidencia pcapng tiene orden de bytes inválido.")
    count = 0
    offset = 0
    packet_blocks = {0x00000002, 0x00000003, 0x00000006}
    while offset + 12 <= len(data):
        block_type = int.from_bytes(data[offset : offset + 4], byteorder)
        length = int.from_bytes(data[offset + 4 : offset + 8], byteorder)
        if length < 12 or length % 4 or offset + length > len(data):
            raise CaptureValidationError("La evidencia pcapng está truncada.")
        trailer = int.from_bytes(data[offset + length - 4 : offset + length], byteorder)
        if trailer != length:
            raise CaptureValidationError("La evidencia pcapng tiene un bloque inconsistente.")
        if block_type in packet_blocks:
            count += 1
        offset += length
    if offset != len(data):
        raise CaptureValidationError("La evidencia pcapng contiene bytes incompletos.")
    return count


class DumpcapEapolProvider:
    """Captura solo EAPOL del cliente local; nunca fuerza reconexión ni inyecta paquetes."""

    def __init__(self, interface: str, executable: str = "dumpcap"):
        if not isinstance(interface, str) or not re.fullmatch(r"[A-Za-z0-9 ._{}:-]{1,120}", interface):
            raise CaptureValidationError("La interfaz de captura no es válida.")
        self.interface = interface
        self.executable = shutil.which(executable)

    def compatibility(self) -> CompatibilityReport:
        if self.executable is None:
            return CompatibilityReport(False, "dumpcap", "localClientEapol", "captureToolUnavailable")
        return CompatibilityReport(True, "dumpcap", "localClientEapol")

    def capture(self, request: CaptureRequest, destination: Path, cancel: Event) -> CaptureArtifact:
        report = self.compatibility()
        if not report.compatible:
            raise CaptureProviderError(report.reason_code or "equipmentIncompatible")
        destination.parent.mkdir(parents=True, exist_ok=True)
        command = [
            self.executable,
            "-i", self.interface,
            "-f", "ether proto 0x888e",
            "-a", f"duration:{request.timeout_seconds}",
            "-a", "filesize:1024",
            "-w", str(destination),
            "-q",
        ]
        process = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        deadline = monotonic() + request.timeout_seconds + 3
        while process.poll() is None:
            if cancel.is_set():
                process.terminate()
                process.wait(timeout=3)
                raise CaptureCancelled("La captura fue cancelada.")
            if monotonic() >= deadline:
                process.terminate()
                process.wait(timeout=3)
                raise CaptureTimedOut("La captura superó el límite.")
            sleep(0.05)
        if process.returncode != 0:
            raise CaptureProviderError("captureToolFailed")
        if not destination.exists():
            raise CaptureProviderError("captureArtifactMissing")
        packet_count = count_pcapng_packets(destination.read_bytes())
        return CaptureArtifact(destination, packet_count, packet_count > 0)


class PrivateEvidenceStore:
    def __init__(self, private_dir: str | Path):
        self.private_dir = Path(private_dir).resolve()
        self.private_dir.mkdir(parents=True, exist_ok=True)

    def artifact_path(self, job_id: str) -> Path:
        return self.private_dir / f"{job_id}.pcapng"

    def record(self, request: CaptureRequest, artifact: CaptureArtifact) -> EvidenceReference:
        path = artifact.path.resolve()
        if not path.is_relative_to(self.private_dir):
            raise CaptureValidationError("La evidencia debe permanecer en el directorio privado.")
        content = path.read_bytes()
        if not content or artifact.packet_count <= 0 or not artifact.has_authentication_exchange:
            raise CaptureValidationError("Una captura vacía o sin autenticación no es evidencia válida.")
        captured_at = utc_now()
        expires_at = captured_at + timedelta(hours=request.retention_hours)
        reference = EvidenceReference(
            reference_id=str(uuid4()),
            sha256_hex=sha256(content).hexdigest(),
            byte_size=len(content),
            packet_count=artifact.packet_count,
            captured_at=captured_at.isoformat(),
            expires_at=expires_at.isoformat(),
        )
        manifest = {
            "referenceId": reference.reference_id,
            "assetId": request.asset_id,
            "clientRef": request.client_ref,
            "sessionId": request.session_id,
            "artifactPath": str(path),
            **reference.to_public_dict(),
        }
        (self.private_dir / f"{reference.reference_id}.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return reference

    def discard(self, path: Path):
        resolved = path.resolve()
        if resolved.is_relative_to(self.private_dir) and resolved.exists():
            resolved.unlink()

    def purge_expired(self, now: datetime | None = None) -> int:
        now = now or utc_now()
        removed = 0
        for manifest_path in self.private_dir.glob("*.json"):
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                expires = datetime.fromisoformat(manifest["expiresAt"])
                artifact = Path(manifest["artifactPath"]).resolve()
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                continue
            if expires <= now:
                if artifact.is_relative_to(self.private_dir) and artifact.exists():
                    artifact.unlink()
                manifest_path.unlink()
                removed += 1
        return removed


class ControlledCaptureService:
    def __init__(self, store: PrivateEvidenceStore):
        self.store = store
        self._jobs: dict[str, CaptureJob] = {}
        self._threads: dict[str, Thread] = {}
        self._cancel: dict[str, Event] = {}
        self._active_assets: set[str] = set()
        self._lock = Lock()

    def start(
        self,
        request: CaptureRequest,
        provider: CaptureProvider,
        permission_check: Callable[[CaptureRequest], bool],
    ) -> str:
        with self._lock:
            if request.asset_id in self._active_assets:
                raise ActiveCaptureError("Ya existe una captura activa para el radio.")
            job = CaptureJob(str(uuid4()), request)
            cancel = Event()
            self._jobs[job.id] = job
            self._cancel[job.id] = cancel
            self._active_assets.add(request.asset_id)
            thread = Thread(
                target=self._run,
                args=(job.id, provider, permission_check),
                name=f"controlled-capture-{job.id}",
                daemon=True,
            )
            self._threads[job.id] = thread
            thread.start()
            return job.id

    def _run(self, job_id, provider, permission_check):
        job = self._jobs[job_id]
        destination = self.store.artifact_path(job_id)
        try:
            if job.status == "cancelled":
                return
            if not permission_check(job.request):
                self._fail(job, "authorizationInvalid")
                return
            compatibility = provider.compatibility()
            if not compatibility.compatible:
                self._fail(job, compatibility.reason_code or "equipmentIncompatible")
                return
            if self._cancel[job_id].is_set() or job.status == "cancelled":
                return
            job.status = next_job_status(job.status, "start")
            job.started_at = utc_now().isoformat()
            artifact = provider.capture(job.request, destination, self._cancel[job_id])
            if self._cancel[job_id].is_set():
                job.status = next_job_status(job.status, "cancel")
                if job.status == "cancelRequested":
                    job.status = next_job_status(job.status, "acknowledgeCancel")
                self.store.discard(destination)
                return
            try:
                job.evidence = self.store.record(job.request, artifact)
            except CaptureValidationError:
                self.store.discard(destination)
                self._fail(job, "emptyOrInvalidEvidence")
                return
            job.status = next_job_status(job.status, "finish")
        except CaptureCancelled:
            self.store.discard(destination)
            if job.status == "running":
                job.status = next_job_status(job.status, "cancel")
            if job.status == "cancelRequested":
                job.status = next_job_status(job.status, "acknowledgeCancel")
        except CaptureTimedOut:
            self.store.discard(destination)
            job.status = next_job_status(job.status, "timeout")
            job.error_code = "captureTimedOut"
        except Exception:
            self.store.discard(destination)
            self._fail(job, "captureFailed")
        finally:
            if job.status in TERMINAL_STATES:
                job.finished_at = job.finished_at or utc_now().isoformat()
            with self._lock:
                self._active_assets.discard(job.request.asset_id)

    def _fail(self, job: CaptureJob, code: str):
        if job.status not in TERMINAL_STATES:
            job.status = next_job_status(job.status, "fail")
        job.error_code = code
        job.finished_at = utc_now().isoformat()

    def cancel(self, job_id: str) -> dict:
        job = self._jobs[job_id]
        with self._lock:
            job.status = next_job_status(job.status, "cancel")
            self._cancel[job_id].set()
            if job.status == "cancelled":
                job.finished_at = utc_now().isoformat()
                self._active_assets.discard(job.request.asset_id)
        return job.to_public_dict()

    def wait(self, job_id: str, timeout: float | None = None) -> dict:
        self._threads[job_id].join(timeout)
        return self._jobs[job_id].to_public_dict()

    def get(self, job_id: str) -> dict:
        return self._jobs[job_id].to_public_dict()
