from fastapi.testclient import TestClient

from app.main import app
from app.state import store

client = TestClient(app)


def setup_function() -> None:
    store.reset_session()
    client.cookies.clear()


def test_dashboard_loads() -> None:
    response = client.get('/')
    assert response.status_code == 200
    assert 'Classroom Guardian' in response.text


def test_locale_cookie_switches_interface() -> None:
    isolated = TestClient(app)
    response = isolated.get('/', headers={'Cookie': 'cg_lang=ru'})
    assert response.status_code == 200
    assert 'Язык интерфейса' in response.text


def test_set_locale_redirect() -> None:
    response = client.get('/locale/kk?next=/report', follow_redirects=False)
    assert response.status_code == 302
    assert response.headers['location'] == '/report'
    assert 'cg_lang=kk' in response.headers.get('set-cookie', '')


def test_start_session_twice_is_blocked() -> None:
    first = client.post('/api/session/start', data={'session_name': 'Алматы • 9A Physics', 'mode': 'replay', 'scenario_id': 'normal-class', 'late_after_minutes': 10})
    assert first.status_code == 200
    second = client.post('/api/session/start', data={'session_name': 'Алматы • 9A Physics', 'mode': 'replay', 'scenario_id': 'normal-class', 'late_after_minutes': 10})
    assert second.status_code == 400
    assert second.json()['message'] == 'A session is already active. End or reset it before starting another one.'


def test_unknown_student_scan_is_rejected() -> None:
    client.post('/api/session/start', data={'session_name': 'Алматы • 9A Physics', 'mode': 'replay', 'scenario_id': 'normal-class', 'late_after_minutes': 10})
    state = client.get('/api/state').json()
    response = client.post('/student-checkin', data={'sid': state['session']['session_id'], 'token': state['session']['token'], 'student_id': 'UNKNOWN-1'})
    assert response.status_code == 400
    assert 'Unknown student ID.' in response.text


def test_session_can_end_and_report_is_available() -> None:
    client.post('/api/session/start', data={'session_name': 'Алматы • 9A Physics', 'mode': 'replay', 'scenario_id': 'normal-class', 'late_after_minutes': 10})
    simulate = client.post('/api/simulate-scan', data={'student_id': '9A-001'})
    assert simulate.status_code == 200
    end = client.post('/api/session/end')
    assert end.status_code == 200
    assert end.json()['message'] == 'Session ended. Final report is ready.'
    report = client.get('/report')
    assert report.status_code == 200
    assert 'Teacher report' in report.text
