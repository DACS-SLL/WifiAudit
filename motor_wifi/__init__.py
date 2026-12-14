"""Motor pasivo para descubrir únicamente redes autorizadas."""

from .discovery import discover_authorized_networks, load_authorization
from .controlled_capture import (
    BackendCapturePermissionValidator, CaptureRequest, ControlledCaptureService,
    DumpcapEapolProvider, PrivateEvidenceStore,
)
from .credential_test import (
    CredentialTestOutcome, CredentialTestService, Handshake, Wpa2DictionaryProvider,
    passphrase_matches,
)
from .models import NetworkObservation
from .netsh import parse_netsh_networks, run_netsh_scan
from .suspicious_ap import (
    AccessPointBaseline, AccessPointObservation, SuspiciousApAlert,
    evaluate_suspicious_ap, evaluate_suspicious_scan,
)

__all__ = [
    "NetworkObservation",
    "CaptureRequest",
    "BackendCapturePermissionValidator",
    "ControlledCaptureService",
    "DumpcapEapolProvider",
    "PrivateEvidenceStore",
    "CredentialTestOutcome",
    "CredentialTestService",
    "Handshake",
    "Wpa2DictionaryProvider",
    "passphrase_matches",
    "AccessPointBaseline",
    "AccessPointObservation",
    "SuspiciousApAlert",
    "evaluate_suspicious_ap",
    "evaluate_suspicious_scan",
    "discover_authorized_networks",
    "load_authorization",
    "parse_netsh_networks",
    "run_netsh_scan",
]
