from __future__ import annotations

import hashlib
import hmac
from io import BytesIO
from typing import Optional

import qrcode

WINDOW_SECONDS = 20
ACCEPT_PREVIOUS_WINDOWS = 1


def current_window(now_ts: float) -> int:
    return int(now_ts // WINDOW_SECONDS)


def _signature(session_id: str, window: int, secret: str) -> str:
    payload = f"{session_id}:{window}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()[:16]


def build_token(session_id: str, secret: str, now_ts: float) -> str:
    window = current_window(now_ts)
    return f"{session_id}.{window}.{_signature(session_id, window, secret)}"


def verify_token(session_id: str, secret: str, token: str, now_ts: float) -> tuple[bool, str]:
    parts = token.split('.')
    if len(parts) != 3:
        return False, "Malformed QR token."
    incoming_session, window_text, sig = parts
    if incoming_session != session_id:
        return False, "QR token belongs to a different session."
    try:
        incoming_window = int(window_text)
    except ValueError:
        return False, "Malformed QR window."
    active_window = current_window(now_ts)
    allowed = {active_window - offset for offset in range(ACCEPT_PREVIOUS_WINDOWS + 1)}
    if incoming_window not in allowed:
        return False, "QR token expired."
    expected = _signature(session_id, incoming_window, secret)
    if not hmac.compare_digest(sig, expected):
        return False, "QR token signature mismatch."
    return True, "QR token accepted."


def generate_qr_png(content: str) -> bytes:
    image = qrcode.make(content)
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    return buffer.getvalue()


def build_checkin_url(base_url: str, session_id: str, token: str, student_id: Optional[str] = None) -> str:
    base = base_url.rstrip('/')
    url = f"{base}/student-checkin?sid={session_id}&token={token}"
    if student_id:
        url += f"&student_id={student_id}"
    return url
