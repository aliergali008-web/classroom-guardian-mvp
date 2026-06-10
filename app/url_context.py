from __future__ import annotations

import os
import socket
from typing import Any
from urllib.parse import urlparse, urlunparse

from fastapi import Request

_LOOPBACK = frozenset({'127.0.0.1', 'localhost', '::1'})


def _detect_lan_ipv4() -> str | None:
    """Pick a routable IPv4 on this machine so phones can open check-in URLs."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.4)
            s.connect(('8.8.8.8', 80))
            addr = s.getsockname()[0]
            if addr and not addr.startswith('127.'):
                return addr
    except OSError:
        pass
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET, socket.SOCK_DGRAM):
            addr = info[4][0]
            if addr and not addr.startswith('127.'):
                return addr
    except OSError:
        pass
    return None


def public_base_url_for_request(request: Request) -> tuple[str, dict[str, Any] | None]:
    """
    Base URL for absolute links embedded in QR codes.

    If the teacher opens the dashboard via localhost, ``request.base_url`` would encode
    ``127.0.0.1`` in the QR — phones then try to open themselves, not this PC. We substitute
    the best-effort LAN IPv4 and return an optional hint for the UI.

    Override anytime with env ``PUBLIC_BASE_URL`` (e.g. ``http://192.168.1.18:8000/``).
    """
    explicit = os.environ.get('PUBLIC_BASE_URL', '').strip()
    if explicit:
        return explicit.rstrip('/') + '/', None

    raw = str(request.base_url)
    parsed = urlparse(raw)
    host = (parsed.hostname or '').lower()
    if host.startswith('0.0.0.0'):
        host = '127.0.0.1'

    if host not in _LOOPBACK:
        return raw, None

    lan = _detect_lan_ipv4()
    if not lan:
        return raw, {'code': 'no_lan'}

    scheme = parsed.scheme or 'http'
    port = parsed.port
    default = 443 if scheme == 'https' else 80
    netloc = f'{lan}:{port}' if port and port != default else lan
    rebuilt = urlunparse((scheme, netloc, '/', '', '', ''))
    if not rebuilt.endswith('/'):
        rebuilt += '/'
    return rebuilt, {'code': 'substituted', 'host': host, 'netloc': netloc}
