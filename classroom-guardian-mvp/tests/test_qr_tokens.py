from app.services.qr_tokens import build_token, verify_token


def test_valid_token_is_accepted() -> None:
    token = build_token('session123', 'secret', now_ts=100.0)
    ok, message = verify_token('session123', 'secret', token, now_ts=100.0)
    assert ok is True
    assert message == 'QR token accepted.'


def test_expired_token_is_rejected() -> None:
    token = build_token('session123', 'secret', now_ts=20.0)
    ok, message = verify_token('session123', 'secret', token, now_ts=90.0)
    assert ok is False
    assert message == 'QR token expired.'


def test_wrong_session_is_rejected() -> None:
    token = build_token('session123', 'secret', now_ts=60.0)
    ok, message = verify_token('different', 'secret', token, now_ts=60.0)
    assert ok is False
    assert message == 'QR token belongs to a different session.'
