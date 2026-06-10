from unittest.mock import Mock

import pytest

from app.i18n import format_qr_network_hint, get_locale_bundles, resolve_locale, safe_next_path


def test_safe_next_path() -> None:
    assert safe_next_path('/') == '/'
    assert safe_next_path('/report') == '/report'
    assert safe_next_path('//evil.com') == '/'
    assert safe_next_path('http://x') == '/'


def test_resolve_locale_defaults_en() -> None:
    req = Mock()
    req.cookies = {}
    assert resolve_locale(req) == 'en'


def test_resolve_locale_from_cookie() -> None:
    req = Mock()
    req.cookies = {'cg_lang': 'ru'}
    assert resolve_locale(req) == 'ru'


def test_get_locale_bundles_russian() -> None:
    ui, scen = get_locale_bundles('ru')
    assert 'Панель' in ui['page_title_dashboard']
    assert scen['normal-class']['label'] == 'Обычный урок'


def test_format_qr_substituted() -> None:
    ui, _ = get_locale_bundles('en')
    text = format_qr_network_hint(ui, {'code': 'substituted', 'host': '127.0.0.1', 'netloc': '192.168.0.5:8000'})
    assert text and '192.168.0.5:8000' in text
