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
from .discovery import AuthorizationError
from .permissions import check_controlled_capture_permission


MAX_CAPTURE_SECONDS = 10 * 60
MAX_RETENTION_HOURS = 7 * 24
DEFAULT_RETENTION_HOURS = 24
DEFAULT_PURGE_INTERVAL_SECONDS = 5 * 60
DEFAULT_PERMISSION_RECHECK_SECONDS = 1.0
TERMINAL_STATES = {"completed", "cancelled", "timedOut", "failed"}
AUTHENTICATION_CRITERION = "eapolFourWayHandshake"
REQUIRED_EAPOL_MESSAGES = frozenset({1, 2, 3, 4})
MAC_PATTERN = re.compile(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")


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
    authorization_id: str = field(repr=False)
    client_ref: str = field(repr=False)
    session_id: str = field(repr=False)
    radio_bssid: str = field(repr=False)
    client_mac: str = field(repr=False)
    timeout_seconds: int
    retention_hours: int = DEFAULT_RETENTION_HOURS
    authentication_criterion: str = AUTHENTICATION_CRITERION

    def __post_init__(self):
        safe = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
        for label, value in (
            ("assetId", self.asset_id),
            ("authorizationId", self.authorization_id),
            ("clientRef", self.client_ref),
            ("sessionId", self.session_id),
        ):
            if not isinstance(value, str) or not safe.fullmatch(value):
                raise CaptureValidationError(f"{label} debe ser un identificador opaco válido.")
        for label, value in (("radioBssid", self.radio_bssid), ("clientMac", self.client_mac)):
            if not isinstance(value, str) or not MAC_PATTERN.fullmatch(value):
                raise CaptureValidationError(f"{label} debe ser una dirección privada válida.")
        if self.radio_bssid.lower() == self.client_mac.lower():
            raise CaptureValidationError("El radio y el cliente deben ser equipos distintos.")
        if not isinstance(self.timeout_seconds, int) or not 1 <= self.timeout_seconds <= MAX_CAPTURE_SECONDS:
            raise CaptureValidationError("El límite debe estar entre 1 y 600 segundos.")
        if not isinstance(self.retention_hours, int) or not 1 <= self.retention_hours <= MAX_RETENTION_HOURS:
            raise CaptureValidationError("La retención debe estar entre 1 y 168 horas.")
        if self.authentication_criterion != AUTHENTICATION_CRITERION:
            raise CaptureValidationError("El criterio de autenticación no está soportado.")


@dataclass(frozen=True)
class CaptureArtifact:
    path: Path
    packet_count: int
    asset_id: str
    client_ref: str
    session_id: str
    authentication_criterion: str
    authentication_messages: frozenset[int]
    authentication_sequence: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class EvidenceReference:
    reference_id: str
    sha256_hex: str
    byte_size: int
    packet_count: int
    authentication_criterion: str
    captured_at: str
    expires_at: str
    artifact_path: Path = field(repr=False, compare=False)

    def to_public_dict(self):
        return {
            "referenceId": self.reference_id,
            "sha256": self.sha256_hex,
            "byteSize": self.byte_size,
            "packetCount": self.packet_count,
            "authenticationCriterion": self.authentication_criterion,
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


class CapturePermissionValidator(Protocol):
    def check(self, request: CaptureRequest) -> None: ...


class BackendCapturePermissionValidator:
    def __init__(self, api_base: str = "http://127.0.0.1:8000/api/v1"):
        self.api_base = api_base

    def check(self, request: CaptureRequest) -> None:
        check_controlled_capture_permission(
            request.authorization_id, request.asset_id, self.api_base
        )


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


def validate_capture_artifact(request: CaptureRequest, artifact: CaptureArtifact) -> None:
    """Exige identidad exacta y el intercambio EAPOL 1–4 del escenario autorizado."""

    if (
        artifact.asset_id != request.asset_id
        or artifact.client_ref != request.client_ref
        or artifact.session_id != request.session_id
    ):
        raise CaptureValidationError("La evidencia no corresponde al radio, cliente y sesión autorizados.")
    if artifact.authentication_criterion != request.authentication_criterion:
        raise CaptureValidationError("La evidencia no cumple el criterio autorizado.")
    if (artifact.packet_count < 4
            or not REQUIRED_EAPOL_MESSAGES.issubset(artifact.authentication_messages)
            or complete_eapol_exchange(artifact.authentication_sequence) is None):
        raise CaptureValidationError("La evidencia no contiene el intercambio EAPOL 1–4 completo.")


def complete_eapol_exchange(
    sequence: tuple[tuple[int, int], ...],
) -> tuple[tuple[int, int], ...] | None:
    """Encuentra una secuencia 1–4 ordenada con contadores del mismo intercambio."""

    for first_index, (first_message, first_counter) in enumerate(sequence):
        if first_message != 1:
            continue
        for second_index in range(first_index + 1, len(sequence)):
            second_message, second_counter = sequence[second_index]
            if second_message != 2 or second_counter != first_counter:
                continue
            for third_index in range(second_index + 1, len(sequence)):
                third_message, third_counter = sequence[third_index]
                if third_message != 3 or third_counter != first_counter + 1:
                    continue
                for fourth_index in range(third_index + 1, len(sequence)):
                    fourth_message, fourth_counter = sequence[fourth_index]
                    if fourth_message == 4 and fourth_counter == third_counter:
                        return (
                            sequence[first_index], sequence[second_index],
                            sequence[third_index], sequence[fourth_index],
                        )
    return None


def _walk_layer_values(value, key=""):
    if isinstance(value, dict):
        for child_key, child_value in value.items():
            yield from _walk_layer_values(child_value, child_key)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_layer_values(child, key)
    else:
        yield key, str(value)


class TsharkEapolAnalyzer:
    """Verifica localmente identidades 802.11 y números del four-way handshake."""

    def __init__(self, executable: str = "tshark"):
        self.executable = shutil.which(executable)
        self.diagnostics: dict[str, object] = {}

    def analyze(self, request: CaptureRequest, path: Path) -> CaptureArtifact:
        self.diagnostics = {}
        if self.executable is None:
            raise CaptureProviderError("captureAnalyzerUnavailable")
        completed = subprocess.run(
            [self.executable, "-n", "-r", str(path), "-Y", "eapol", "-T", "json"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if completed.returncode != 0:
            raise CaptureProviderError("captureAnalyzerFailed")
        try:
            packets = json.loads(completed.stdout)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise CaptureProviderError("captureAnalyzerFailed") from error
        sequence: list[tuple[int, int]] = []
        matching_frames = 0
        radio = request.radio_bssid.lower()
        client = request.client_mac.lower()
        for packet in packets if isinstance(packets, list) else []:
            layers = packet.get("_source", {}).get("layers", {}) if isinstance(packet, dict) else {}
            addresses: set[str] = set()
            packet_messages: set[int] = set()
            replay_counters: set[int] = set()
            for key, value in _walk_layer_values(layers):
                lowered_key = key.lower()
                addresses.update(item.lower() for item in MAC_PATTERN.findall(value))
                if "keydes.msgnr" in lowered_key:
                    for number in re.findall(r"\b[1-4]\b", value):
                        packet_messages.add(int(number))
                if "keydes.replay_counter" in lowered_key:
                    match = re.search(r"(?:0x[0-9a-fA-F]+|\d+)", value)
                    if match:
                        replay_counters.add(int(match.group(0), 0))
            if radio in addresses and client in addresses:
                matching_frames += 1
                if len(packet_messages) == 1 and len(replay_counters) == 1:
                    sequence.append((next(iter(packet_messages)), next(iter(replay_counters))))
        messages = frozenset(message for message, _ in sequence)
        if len(sequence) < 4:
            integrity = "menosDeCuatroMensajesValidos"
        elif not REQUIRED_EAPOL_MESSAGES.issubset(messages):
            integrity = "faltanMensajesDelIntercambio"
        elif complete_eapol_exchange(tuple(sequence)) is None:
            integrity = "secuenciaNoCoherente"
        else:
            integrity = "intercambioCompleto"
        self.diagnostics = {
            "eapolFrames": len(packets) if isinstance(packets, list) else 0,
            "matchingFrames": matching_frames,
            "parsedFrames": len(sequence),
            "messageNumbers": sorted(messages),
            "integrity": integrity,
        }
        return CaptureArtifact(
            path=path,
            packet_count=len(sequence),
            asset_id=request.asset_id,
            client_ref=request.client_ref,
            session_id=request.session_id,
            authentication_criterion=request.authentication_criterion,
            authentication_messages=messages,
            authentication_sequence=tuple(sequence),
        )


class DumpcapEapolProvider:
    """Captura solo EAPOL; nunca fuerza reconexión ni inyecta paquetes."""

    LINK_MODES = ("managed", "monitor")
    MANAGED_CAPTURE_FILTER = "ether proto 0x888e"

    def __init__(self, interface: str, executable: str = "dumpcap",
                 analyzer: TsharkEapolAnalyzer | None = None,
                 link_mode: str = "managed", capture_filter: str | None = None):
        if not isinstance(interface, str) or not re.fullmatch(r"[A-Za-z0-9 ._{}:-]{1,120}", interface):
            raise CaptureValidationError("La interfaz de captura no es válida.")
        if link_mode not in self.LINK_MODES:
            raise CaptureValidationError("El modo de enlace debe ser managed o monitor.")
        self.interface = interface
        self.executable = shutil.which(executable)
        self.analyzer = analyzer or TsharkEapolAnalyzer()
        self.link_mode = link_mode
        # En modo gestionado (cliente) EAPOL viaja como EtherType 0x888e, así que el
        # filtro de captura deja solo ese tráfico. En modo monitor las tramas son
        # 802.11 (radiotap) y ese filtro BPF descartaría todo EAPOL; por eso no se
        # aplica filtro de captura y el analizador acota el archivo temporal a las dos
        # direcciones autorizadas. `capture_filter` permite anular este criterio.
        if capture_filter is None:
            capture_filter = self.MANAGED_CAPTURE_FILTER if link_mode == "managed" else ""
        self.capture_filter = capture_filter
        self.diagnostics: dict[str, object] = {}

    @staticmethod
    def _diagnose(captured_packets: int, counts: dict[str, object]) -> str:
        """Nombra la primera etapa que falló usando solo recuentos, sin direcciones."""
        if counts.get("integrity") == "intercambioCompleto":
            return "intercambioCompleto"
        if captured_packets == 0:
            return "sinPaquetesCapturados"
        if counts.get("eapolFrames", 0) == 0:
            return "sinTramasEapol"
        if counts.get("matchingFrames", 0) == 0:
            return "sinTramasDelParAutorizado"
        if counts.get("parsedFrames", 0) < 4:
            return "intercambioIncompleto"
        return str(counts.get("integrity") or "sinDiagnostico")

    def compatibility(self) -> CompatibilityReport:
        if self.executable is None:
            return CompatibilityReport(False, "dumpcap+tshark", "verifiedFourWayHandshake", "captureToolUnavailable")
        if self.analyzer.executable is None:
            return CompatibilityReport(False, "dumpcap+tshark", "verifiedFourWayHandshake", "captureAnalyzerUnavailable")
        return CompatibilityReport(True, "dumpcap+tshark", "verifiedFourWayHandshake")

    def capture(self, request: CaptureRequest, destination: Path, cancel: Event) -> CaptureArtifact:
        self.diagnostics = {"stage": "starting"}
        report = self.compatibility()
        if not report.compatible:
            raise CaptureProviderError(report.reason_code or "equipmentIncompatible")
        destination.parent.mkdir(parents=True, exist_ok=True)
        command = [self.executable, "-i", self.interface]
        if self.capture_filter:
            command += ["-f", self.capture_filter]
        command += [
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
            self.diagnostics = {"stage": "dumpcapFailed"}
            raise CaptureProviderError("captureToolFailed")
        if not destination.exists():
            self.diagnostics = {"stage": "captureMissing"}
            raise CaptureProviderError("captureArtifactMissing")
        self.diagnostics = {"stage": "pcapngValidation"}
        captured_packets = count_pcapng_packets(destination.read_bytes())
        self.diagnostics = {"stage": "tsharkAnalysis", "capturedPackets": captured_packets}
        artifact = self.analyzer.analyze(request, destination)
        diagnostics = {
            "stage": "analyzed",
            "linkMode": self.link_mode,
            "captureFilter": self.capture_filter or "(ninguno)",
            "capturedPackets": captured_packets,
            **getattr(self.analyzer, "diagnostics", {}),
        }
        diagnostics["diagnosis"] = self._diagnose(captured_packets, diagnostics)
        self.diagnostics = diagnostics
        return artifact


class PrivateEvidenceStore:
    def __init__(self, private_dir: str | Path, clock: Callable[[], datetime] = utc_now):
        self.private_dir = Path(private_dir).resolve()
        self.private_dir.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self._lock = Lock()

    def artifact_path(self, job_id: str) -> Path:
        return self.private_dir / f"{job_id}.pcapng"

    def record(self, request: CaptureRequest, artifact: CaptureArtifact) -> EvidenceReference:
        validate_capture_artifact(request, artifact)
        path = artifact.path.resolve()
        if not path.is_relative_to(self.private_dir):
            raise CaptureValidationError("La evidencia debe permanecer en el directorio privado.")
        content = path.read_bytes()
        if not content:
            raise CaptureValidationError("Una captura vacía no es evidencia válida.")
        captured_at = self.clock()
        expires_at = captured_at + timedelta(hours=request.retention_hours)
        reference = EvidenceReference(
            reference_id=str(uuid4()),
            sha256_hex=sha256(content).hexdigest(),
            byte_size=len(content),
            packet_count=artifact.packet_count,
            authentication_criterion=artifact.authentication_criterion,
            captured_at=captured_at.isoformat(),
            expires_at=expires_at.isoformat(),
            artifact_path=path,
        )
        manifest = {
            "referenceId": reference.reference_id,
            "assetId": request.asset_id,
            "clientRef": request.client_ref,
            "sessionId": request.session_id,
            "artifactPath": str(path),
            "eapolMessageNumbers": sorted(artifact.authentication_messages),
            "eapolReplaySequence": [
                {"message": message, "replayCounter": counter}
                for message, counter in (complete_eapol_exchange(artifact.authentication_sequence) or ())
            ],
            **reference.to_public_dict(),
        }
        manifest_path = self.private_dir / f"{reference.reference_id}.json"
        temporary = manifest_path.with_suffix(".json.tmp")
        with self._lock:
            try:
                temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
                temporary.replace(manifest_path)
            finally:
                if temporary.exists():
                    temporary.unlink()
        return reference

    def discard(self, path: Path):
        resolved = path.resolve()
        with self._lock:
            if resolved.is_relative_to(self.private_dir) and resolved.exists():
                resolved.unlink()

    def discard_reference(self, reference: EvidenceReference):
        manifest = self.private_dir / f"{reference.reference_id}.json"
        with self._lock:
            if reference.artifact_path.is_relative_to(self.private_dir) and reference.artifact_path.exists():
                reference.artifact_path.unlink()
            if manifest.exists():
                manifest.unlink()

    def purge_expired(self, now: datetime | None = None) -> int:
        now = now or self.clock()
        removed = 0
        with self._lock:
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


class EvidenceRetentionScheduler:
    """Purga al iniciar y después con un intervalo fijo hasta cerrar el servicio."""

    def __init__(self, store: PrivateEvidenceStore, interval_seconds: float):
        if interval_seconds <= 0:
            raise ValueError("El intervalo de purga debe ser positivo.")
        self.store = store
        self.interval_seconds = interval_seconds
        self._stop = Event()
        self.store.purge_expired()
        self._thread = Thread(target=self._run, name="evidence-retention-purge", daemon=True)
        self._thread.start()

    def _run(self):
        while not self._stop.wait(self.interval_seconds):
            try:
                self.store.purge_expired()
            except OSError:
                continue

    def close(self):
        self._stop.set()
        self._thread.join(timeout=1)


class ControlledCaptureService:
    def __init__(
        self,
        store: PrivateEvidenceStore,
        permission_validator: CapturePermissionValidator,
        purge_interval_seconds: float = DEFAULT_PURGE_INTERVAL_SECONDS,
        permission_recheck_seconds: float = DEFAULT_PERMISSION_RECHECK_SECONDS,
    ):
        if permission_recheck_seconds <= 0:
            raise ValueError("El intervalo de validación del permiso debe ser positivo.")
        self.store = store
        self.permission_validator = permission_validator
        self._jobs: dict[str, CaptureJob] = {}
        self._threads: dict[str, Thread] = {}
        self._cancel: dict[str, Event] = {}
        self._active_assets: set[str] = set()
        self._lock = Lock()
        self.permission_recheck_seconds = permission_recheck_seconds
        self._retention = EvidenceRetentionScheduler(store, purge_interval_seconds)

    def start(self, request: CaptureRequest, provider: CaptureProvider) -> str:
        self.store.purge_expired()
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
                args=(job.id, provider),
                name=f"controlled-capture-{job.id}",
                daemon=True,
            )
            self._threads[job.id] = thread
            thread.start()
            return job.id

    def _acknowledge_cancel_locked(self, job: CaptureJob, error_code: str | None = None):
        if job.status == "pending":
            job.status = next_job_status(job.status, "cancel")
        elif job.status == "running":
            job.status = next_job_status(job.status, "cancel")
        if job.status == "cancelRequested":
            job.status = next_job_status(job.status, "acknowledgeCancel")
        job.evidence = None
        job.error_code = error_code

    def _watch_permission(self, request: CaptureRequest, stop: Event,
                          revoked: Event, cancel: Event):
        while not stop.wait(self.permission_recheck_seconds):
            try:
                self.permission_validator.check(request)
            except AuthorizationError:
                revoked.set()
                cancel.set()
                return

    def _fail_locked(self, job: CaptureJob, code: str):
        if job.status not in TERMINAL_STATES:
            job.status = next_job_status(job.status, "fail")
        job.error_code = code
        job.finished_at = utc_now().isoformat()

    def _run(self, job_id: str, provider: CaptureProvider):
        job = self._jobs[job_id]
        cancel = self._cancel[job_id]
        destination = self.store.artifact_path(job_id)
        reference: EvidenceReference | None = None
        permission_stop = Event()
        permission_revoked = Event()
        permission_thread: Thread | None = None
        try:
            with self._lock:
                if cancel.is_set() or job.status == "cancelled":
                    self._acknowledge_cancel_locked(job)
                    return
            self.permission_validator.check(job.request)
            compatibility = provider.compatibility()
            if not compatibility.compatible:
                with self._lock:
                    if cancel.is_set():
                        self._acknowledge_cancel_locked(job)
                    else:
                        self._fail_locked(job, compatibility.reason_code or "equipmentIncompatible")
                return
            with self._lock:
                if cancel.is_set() or job.status == "cancelled":
                    self._acknowledge_cancel_locked(job)
                    return
                job.status = next_job_status(job.status, "start")
                job.started_at = utc_now().isoformat()
            permission_thread = Thread(
                target=self._watch_permission,
                args=(job.request, permission_stop, permission_revoked, cancel),
                name=f"controlled-capture-permission-{job.id}",
                daemon=True,
            )
            permission_thread.start()
            artifact = provider.capture(job.request, destination, cancel)
            if permission_revoked.is_set():
                self.store.discard(destination)
                with self._lock:
                    self._acknowledge_cancel_locked(job, "authorizationRevoked")
                return
            if cancel.is_set():
                with self._lock:
                    self._acknowledge_cancel_locked(job)
                self.store.discard(destination)
                return
            try:
                self.permission_validator.check(job.request)
            except AuthorizationError:
                permission_revoked.set()
                cancel.set()
                self.store.discard(destination)
                with self._lock:
                    self._acknowledge_cancel_locked(job, "authorizationRevoked")
                return
            try:
                reference = self.store.record(job.request, artifact)
            except CaptureValidationError:
                self.store.discard(destination)
                with self._lock:
                    if cancel.is_set() or job.status == "cancelRequested":
                        self._acknowledge_cancel_locked(job)
                    else:
                        self._fail_locked(job, "emptyOrInvalidEvidence")
                return

            try:
                self.permission_validator.check(job.request)
            except AuthorizationError:
                permission_revoked.set()
                cancel.set()
            permission_stop.set()
            if permission_thread is not None:
                permission_thread.join(timeout=max(1.0, self.permission_recheck_seconds + 0.5))

            discard_reference = False
            with self._lock:
                if permission_revoked.is_set():
                    self._acknowledge_cancel_locked(job, "authorizationRevoked")
                    discard_reference = True
                elif cancel.is_set() or job.status == "cancelRequested":
                    self._acknowledge_cancel_locked(job)
                    discard_reference = True
                else:
                    job.evidence = reference
                    job.status = next_job_status(job.status, "finish")
            if discard_reference:
                self.store.discard_reference(reference)
        except AuthorizationError:
            self.store.discard(destination)
            with self._lock:
                if permission_revoked.is_set() or job.status in {"running", "cancelRequested"}:
                    self._acknowledge_cancel_locked(job, "authorizationRevoked")
                elif cancel.is_set() or job.status == "cancelled":
                    self._acknowledge_cancel_locked(job)
                else:
                    self._fail_locked(job, "authorizationInvalid")
        except CaptureCancelled:
            self.store.discard(destination)
            with self._lock:
                self._acknowledge_cancel_locked(
                    job, "authorizationRevoked" if permission_revoked.is_set() else None
                )
        except CaptureTimedOut:
            self.store.discard(destination)
            with self._lock:
                if permission_revoked.is_set():
                    self._acknowledge_cancel_locked(job, "authorizationRevoked")
                elif cancel.is_set() or job.status == "cancelRequested":
                    self._acknowledge_cancel_locked(job)
                else:
                    job.status = next_job_status(job.status, "timeout")
                    job.error_code = "captureTimedOut"
        except Exception:
            if reference is not None:
                self.store.discard_reference(reference)
            else:
                self.store.discard(destination)
            with self._lock:
                if permission_revoked.is_set():
                    self._acknowledge_cancel_locked(job, "authorizationRevoked")
                elif cancel.is_set() or job.status in {"cancelRequested", "cancelled"}:
                    self._acknowledge_cancel_locked(job)
                else:
                    self._fail_locked(job, "captureFailed")
        finally:
            permission_stop.set()
            if permission_thread is not None and permission_thread.is_alive():
                permission_thread.join(timeout=max(1.0, self.permission_recheck_seconds + 0.5))
            with self._lock:
                if job.status in TERMINAL_STATES:
                    job.finished_at = job.finished_at or utc_now().isoformat()
                self._active_assets.discard(job.request.asset_id)

    def cancel(self, job_id: str) -> dict:
        with self._lock:
            job = self._jobs[job_id]
            job.status = next_job_status(job.status, "cancel")
            self._cancel[job_id].set()
            if job.status == "cancelled":
                job.finished_at = utc_now().isoformat()
                self._active_assets.discard(job.request.asset_id)
            return job.to_public_dict()

    def wait(self, job_id: str, timeout: float | None = None) -> dict:
        self._threads[job_id].join(timeout)
        return self.get(job_id)

    def get(self, job_id: str) -> dict:
        with self._lock:
            return self._jobs[job_id].to_public_dict()

    def close(self):
        self._retention.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
