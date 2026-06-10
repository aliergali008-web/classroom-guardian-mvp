from datetime import datetime, timedelta

from app.models import Student
from app.services.attendance import apply_manual_override, apply_scan, build_attendance_map, finalize_absences

ROSTER = [Student(student_id='9A-001', full_name='Аружан Сәрсенқызы', homeroom='9A')]


def test_duplicate_scan_is_idempotent() -> None:
    attendance = build_attendance_map(ROSTER)
    record = attendance['9A-001']
    started_at = datetime(2026, 4, 19, 9, 0, 0)
    checked_at = started_at + timedelta(minutes=2)
    _, first_message, changed = apply_scan(record, started_at, checked_at, late_after_minutes=10)
    assert changed is True
    assert first_message == 'Checked in successfully.'
    _, second_message, changed_again = apply_scan(record, started_at, checked_at + timedelta(minutes=1), late_after_minutes=10)
    assert changed_again is False
    assert second_message == 'Duplicate scan ignored; attendance was already recorded.'


def test_manual_override_can_correct_status() -> None:
    attendance = build_attendance_map(ROSTER)
    record = attendance['9A-001']
    apply_manual_override(record, status='late', note='Teacher corrected a failed scan.', changed_at=datetime(2026, 4, 19, 9, 11, 0))
    assert record.status == 'late'
    assert record.source == 'manual'
    assert record.note == 'Teacher corrected a failed scan.'


def test_finalize_absences_marks_unscanned_students_absent() -> None:
    attendance = build_attendance_map(ROSTER)
    finalize_absences(attendance, datetime(2026, 4, 19, 9, 45, 0))
    assert attendance['9A-001'].status == 'absent'
    assert attendance['9A-001'].source == 'auto-finalized'
