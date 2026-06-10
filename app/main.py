from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Form, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.i18n import (
    LOCALE_COOKIE,
    SUPPORTED,
    format_qr_network_hint,
    get_locale_bundles,
    localize_scenarios,
    resolve_locale,
    safe_next_path,
)
from app.services.qr_tokens import build_checkin_url, generate_qr_png
from app.services.reporting import report_as_text
from app.state import store
from app.url_context import public_base_url_for_request

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title='Classroom Guardian MVP', version='1.0.0')
app.mount('/static', StaticFiles(directory=BASE_DIR / 'static'), name='static')
templates = Jinja2Templates(directory=str(BASE_DIR / 'templates'))
templates.env.filters['pathquote'] = lambda p: quote(p or '/', safe='/')


def _dashboard_payload(request: Request) -> dict:
    locale = resolve_locale(request)
    ui, scen_tr = get_locale_bundles(locale)
    public_base, qr_hint = public_base_url_for_request(request)
    payload = store.dashboard_state(public_base)
    payload = {
        **payload,
        'scenarios': localize_scenarios(payload['scenarios'], scen_tr),
        'locale': locale,
        'ui': ui,
    }
    hint_text = format_qr_network_hint(ui, qr_hint)
    if hint_text:
        payload['qr_network_hint'] = hint_text
    return payload


@app.get('/locale/{lang}')
def set_locale(lang: str, next_url: str = Query('/', alias='next')) -> RedirectResponse:
    if lang not in SUPPORTED:
        lang = 'en'
    target = safe_next_path(next_url)
    response = RedirectResponse(url=target, status_code=302)
    response.set_cookie(LOCALE_COOKIE, lang, max_age=365 * 24 * 3600, httponly=False, samesite='lax', path='/')
    return response


@app.get('/', response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    state = _dashboard_payload(request)
    return templates.TemplateResponse(
        request,
        'index.html',
        {
            'request': request,
            'locale': state['locale'],
            'ui': state['ui'],
            'initial_state_json': json.dumps(state, ensure_ascii=False),
            'scenarios': state['scenarios'],
        },
    )

@app.get('/api/state')
def api_state(request: Request) -> JSONResponse:
    return JSONResponse(_dashboard_payload(request))

@app.post('/api/session/start')
def api_start_session(session_name: str = Form('Алматы • 9A Science'), mode: str = Form('replay'), scenario_id: str = Form(''), late_after_minutes: int = Form(10), teacher_note: str = Form('')) -> JSONResponse:
    ok, message = store.start_session(session_name=session_name, mode=mode, scenario_id=scenario_id or None, late_after_minutes=late_after_minutes, teacher_note=teacher_note)
    return JSONResponse({'ok': ok, 'message': message}, status_code=200 if ok else 400)

@app.post('/api/session/end')
def api_end_session() -> JSONResponse:
    ok, message = store.end_session()
    return JSONResponse({'ok': ok, 'message': message}, status_code=200 if ok else 400)

@app.post('/api/session/reset')
def api_reset_session() -> JSONResponse:
    ok, message = store.reset_session()
    return JSONResponse({'ok': ok, 'message': message}, status_code=200 if ok else 400)

@app.post('/api/teacher/override')
def api_teacher_override(student_id: str = Form(...), status: str = Form(...), note: str = Form('')) -> JSONResponse:
    ok, message = store.manual_override(student_id=student_id, status=status, note=note)
    return JSONResponse({'ok': ok, 'message': message}, status_code=200 if ok else 400)

@app.post('/api/simulate-scan')
def api_simulate_scan(student_id: str = Form(...)) -> JSONResponse:
    ok, message = store.simulate_scan(student_id)
    return JSONResponse({'ok': ok, 'message': message}, status_code=200 if ok else 400)

@app.post('/api/live-reading')
async def api_live_reading(request: Request) -> JSONResponse:
    payload = await request.json()
    ok, message = store.ingest_live_reading(payload)
    return JSONResponse({'ok': ok, 'message': message}, status_code=200 if ok else 400)

@app.get('/api/qr.png')
def api_qr_png(request: Request, sid: str, token: str) -> Response:
    public_base, _hint = public_base_url_for_request(request)
    state = store.dashboard_state(public_base)
    session = state.get('session')
    if not session or session['status'] != 'active' or session['session_id'] != sid:
        return Response(status_code=404)
    content = build_checkin_url(public_base, sid, token)
    return Response(content=generate_qr_png(content), media_type='image/png')

@app.get('/student-checkin', response_class=HTMLResponse)
def student_checkin_page(request: Request, sid: str = '', token: str = '', student_id: str = '') -> HTMLResponse:
    locale = resolve_locale(request)
    ui, _ = get_locale_bundles(locale)
    public_base, _hint = public_base_url_for_request(request)
    session = store.dashboard_state(public_base).get('session')
    return templates.TemplateResponse(
        request,
        'student_checkin.html',
        {'request': request, 'locale': locale, 'ui': ui, 'sid': sid, 'token': token, 'student_id': student_id, 'session': session, 'result': None},
    )

@app.post('/student-checkin', response_class=HTMLResponse)
def student_checkin_submit(request: Request, sid: str = Form(...), token: str = Form(...), student_id: str = Form(...)) -> HTMLResponse:
    locale = resolve_locale(request)
    ui, _ = get_locale_bundles(locale)
    ok, message = store.submit_scan(student_id=student_id.strip(), token=token.strip())
    public_base, _hint = public_base_url_for_request(request)
    session = store.dashboard_state(public_base).get('session')
    return templates.TemplateResponse(
        request,
        'student_checkin.html',
        {'request': request, 'locale': locale, 'ui': ui, 'sid': sid, 'token': token, 'student_id': student_id, 'session': session, 'result': {'ok': ok, 'message': message}},
        status_code=200 if ok else 400,
    )

@app.get('/report', response_class=HTMLResponse)
def report_page(request: Request) -> HTMLResponse:
    locale = resolve_locale(request)
    ui, _ = get_locale_bundles(locale)
    report = store.current_report()
    report_ui = {'sparkline_no_data': ui.get('sparkline_no_data', 'No data yet')}
    return templates.TemplateResponse(
        request,
        'report.html',
        {
            'request': request,
            'locale': locale,
            'ui': ui,
            'report': report,
            'report_json': json.dumps(report, ensure_ascii=False),
            'report_ui_json': json.dumps(report_ui, ensure_ascii=False),
        },
    )

@app.get('/report/export/txt')
def report_export_txt() -> PlainTextResponse:
    report = store.current_report()
    return PlainTextResponse(report_as_text(report), headers={'Content-Disposition': 'attachment; filename="classroom_guardian_report.txt"'})

@app.get('/report/export/json')
def report_export_json() -> JSONResponse:
    return JSONResponse(store.current_report())
