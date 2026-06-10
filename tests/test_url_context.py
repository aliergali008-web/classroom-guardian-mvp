from unittest.mock import Mock

import pytest

from app.url_context import public_base_url_for_request


def test_explicit_public_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('PUBLIC_BASE_URL', 'http://192.168.3.10:8000')
    req = Mock()
    req.base_url = 'http://127.0.0.1:8000/'
    base, hint = public_base_url_for_request(req)
    assert base == 'http://192.168.3.10:8000/'
    assert hint is None


def test_localhost_replaced_with_lan(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('PUBLIC_BASE_URL', raising=False)
    monkeypatch.setattr('app.url_context._detect_lan_ipv4', lambda: '10.20.30.40')
    req = Mock()
    req.base_url = 'http://127.0.0.1:8000/'
    base, hint = public_base_url_for_request(req)
    assert base == 'http://10.20.30.40:8000/'
    assert hint and hint.get('code') == 'substituted' and '10.20.30.40' in hint.get('netloc', '')


def test_non_loopback_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('PUBLIC_BASE_URL', raising=False)
    req = Mock()
    req.base_url = 'http://192.168.1.5:8000/'
    base, hint = public_base_url_for_request(req)
    assert base == 'http://192.168.1.5:8000/'
    assert hint is None
