"""Motor pasivo para descubrir únicamente redes autorizadas."""

from .discovery import discover_authorized_networks, load_authorization
from .models import NetworkObservation
from .netsh import parse_netsh_networks, run_netsh_scan

__all__ = [
    "NetworkObservation",
    "discover_authorized_networks",
    "load_authorization",
    "parse_netsh_networks",
    "run_netsh_scan",
]
