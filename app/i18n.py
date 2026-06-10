from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import Request

LOCALE_COOKIE = 'cg_lang'
SUPPORTED = frozenset({'en', 'ru', 'kk'})
_LOCALES_DIR = Path(__file__).resolve().parent / 'locales'


@lru_cache
def _read_locale_file(code: str) -> dict[str, Any]:
    path = _LOCALES_DIR / f'{code}.json'
    if not path.exists():
        return {}
    with path.open(encoding='utf-8') as fh:
        return json.load(fh)


def resolve_locale(request: Request) -> str:
    code = (request.cookies.get(LOCALE_COOKIE) or 'en').lower()
    if code not in SUPPORTED:
        return 'en'
    return code


def get_locale_bundles(locale: str) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    """Flat UI strings plus per-scenario field overrides."""
    locale = locale if locale in SUPPORTED else 'en'
    en_raw = _read_locale_file('en')
    ui: dict[str, str] = dict(en_raw.get('ui') or {})
    scen_tr: dict[str, dict[str, str]] = {sid: dict(fields) for sid, fields in (en_raw.get('scenarios') or {}).items()}
    if locale != 'en':
        loc_raw = _read_locale_file(locale)
        ui.update(loc_raw.get('ui') or {})
        for sid, fields in (loc_raw.get('scenarios') or {}).items():
            scen_tr.setdefault(sid, {})
            scen_tr[sid].update(fields)
    return ui, scen_tr


def localize_scenarios(items: list[dict[str, Any]], scenario_tr: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items:
        sid = item.get('id')
        tr = scenario_tr.get(sid) if sid else None
        if not tr:
            out.append(item)
            continue
        merged = dict(item)
        for key in ('label', 'description', 'session_name', 'classroom_label'):
            if tr.get(key):
                merged[key] = tr[key]
        out.append(merged)
    return out


def format_qr_network_hint(ui: dict[str, str], hint: dict[str, Any] | None) -> str | None:
    if not hint:
        return None
    code = hint.get('code')
    if code == 'substituted':
        tpl = ui.get('qr_hint_substituted', '')
        return tpl.format(host=hint.get('host', ''), netloc=hint.get('netloc', ''))
    if code == 'no_lan':
        return ui.get('qr_hint_no_lan', '')
    return None


def safe_next_path(raw: str | None) -> str:
    if not raw or not raw.startswith('/') or raw.startswith('//'):
        return '/'
    return raw.split('?', 1)[0].split('#', 1)[0] or '/'
