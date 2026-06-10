from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.services.qr_tokens import build_checkin_url, generate_qr_png
from app.services.reporting import report_as_text
from app.state import store

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title='Classroom Guardian MVP', version='1.0.0')
app.mount('/static', StaticFiles(directory=BASE_DIR / 'static'), name='static')
templates = Jinja2Templates(directory=str(BASE_DIR / 'templates'))

@app.get('/', response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    state = store.dashboard_state(str(request.base_url))
    return templates.TemplateResponse(request, 'index.html', {'request': request, 'initial_state_json': json.dumps(state, ensure_ascii=False), 'scenarios': state['scenarios']})

@app.get('/api/state')
def api_state(request: Request) -> JSONResponse:
    return JSONResponse(store.dashboard_state(str(request.base_url)))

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
    state = store.dashboard_state(str(request.base_url))
    session = state.get('session')
    if not session or session['status'] != 'active' or session['session_id'] != sid:
        return Response(status_code=404)
    content = build_checkin_url(str(request.base_url), sid, token)
    return Response(content=generate_qr_png(content), media_type='image/png')

@app.get('/student-checkin', response_class=HTMLResponse)
def student_checkin_page(request: Request, sid: str = '', token: str = '', student_id: str = '') -> HTMLResponse:
    session = store.dashboard_state(str(request.base_url)).get('session')
    return templates.TemplateResponse(request, 'student_checkin.html', {'request': request, 'sid': sid, 'token': token, 'student_id': student_id, 'session': session, 'result': None})

@app.post('/student-checkin', response_class=HTMLResponse)
def student_checkin_submit(request: Request, sid: str = Form(...), token: str = Form(...), student_id: str = Form(...)) -> HTMLResponse:
    ok, message = store.submit_scan(student_id=student_id.strip(), token=token.strip())
    session = store.dashboard_state(str(request.base_url)).get('session')
    return templates.TemplateResponse(request, 'student_checkin.html', {'request': request, 'sid': sid, 'token': token, 'student_id': student_id, 'session': session, 'result': {'ok': ok, 'message': message}}, status_code=200 if ok else 400)

@app.get('/report', response_class=HTMLResponse)
def report_page(request: Request) -> HTMLResponse:
    report = store.current_report()
    return templates.TemplateResponse(request, 'report.html', {'request': request, 'report': report, 'report_json': json.dumps(report, ensure_ascii=False)})

@app.get('/report/export/txt')
def report_export_txt() -> PlainTextResponse:
    report = store.current_report()
    return PlainTextResponse(report_as_text(report), headers={'Content-Disposition': 'attachment; filename="classroom_guardian_report.txt"'})

@app.get('/report/export/json')
def report_export_json() -> JSONResponse:
    return JSONResponse(store.current_report())
