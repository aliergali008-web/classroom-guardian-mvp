from datetime import datetime, timedelta

from app.models import AttendanceRecord, SessionState, Student
from app.services.reporting import build_report
from app.services.sensors import build_reading


def test_poor_air_quality_scenario_generates_ventilation_recommendation() -> None:
    started_at = datetime(2026, 4, 19, 9, 0, 0)
    session = SessionState(
        session_id='abc12345',
        session_name='Алматы • 9A Math',
        mode='replay',
        scenario_id='poor-air-quality',
        classroom_label='Almaty School Demo • Room 109',
        late_after_minutes=10,
        started_at=started_at,
        qr_secret='secret',
        attendance={'9A-001': AttendanceRecord(student_id='9A-001', status='present'), '9A-002': AttendanceRecord(student_id='9A-002', status='late'), '9A-003': AttendanceRecord(student_id='9A-003', status='absent')},
        readings=[build_reading({'temperature_c': 22.5, 'humidity_pct': 42, 'air_quality_index': 34}, started_at, 0, 'replay'), build_reading({'temperature_c': 24.0, 'humidity_pct': 45, 'air_quality_index': 71}, started_at + timedelta(minutes=30), 30, 'replay')],
        status='ended',
        ended_at=started_at + timedelta(minutes=40),
    )
    roster = {'9A-001': Student(student_id='9A-001', full_name='Аружан Сәрсенқызы', homeroom='9A'), '9A-002': Student(student_id='9A-002', full_name='Алихан Нұрланұлы', homeroom='9A'), '9A-003': Student(student_id='9A-003', full_name='Айгерім Қуатқызы', homeroom='9A')}
    report = build_report(session, roster)
    assert report['attendance_rate'] == 66.7
    assert 'ventilation' in report['comfort_summary'].lower()
    assert 'open windows or increase ventilation' in report['recommendation'].lower()
    assert report['absent_students'][0]['full_name'] == 'Айгерім Қуатқызы'


def test_missing_environment_data_is_reported_honestly() -> None:
    started_at = datetime(2026, 4, 19, 9, 0, 0)
    session = SessionState(
        session_id='abc12345',
        session_name='Алматы • 9A Literature',
        mode='replay',
        scenario_id='sensor-unavailable',
        classroom_label='Almaty School Demo • Room 305',
        late_after_minutes=10,
        started_at=started_at,
        qr_secret='secret',
        attendance={'9A-001': AttendanceRecord(student_id='9A-001', status='present')},
        readings=[],
        status='ended',
        ended_at=started_at + timedelta(minutes=40),
    )
    roster = {'9A-001': Student(student_id='9A-001', full_name='Аружан Сәрсенқызы', homeroom='9A')}
    report = build_report(session, roster)
    assert report['comfort_summary'] == 'No classroom condition data was captured.'
    assert 'connect the live sensor' in report['recommendation'].lower()
