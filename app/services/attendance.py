from __future__ import annotations

from datetime import datetime

from app.models import AttendanceRecord, Student


def build_attendance_map(roster: list[Student]) -> dict[str, AttendanceRecord]:
    return {student.student_id: AttendanceRecord(student_id=student.student_id) for student in roster}


def compute_arrival_status(started_at: datetime, checked_in_at: datetime, late_after_minutes: int) -> str:
    elapsed_minutes = (checked_in_at - started_at).total_seconds() / 60
    return "late" if elapsed_minutes > late_after_minutes else "present"


def apply_scan(record: AttendanceRecord, started_at: datetime, checked_in_at: datetime, late_after_minutes: int) -> tuple[AttendanceRecord, str, bool]:
    status = compute_arrival_status(started_at, checked_in_at, late_after_minutes)
    if record.status in {"present", "late"}:
        return record, "Duplicate scan ignored; attendance was already recorded.", False
    if record.first_checkin_at is None:
        record.first_checkin_at = checked_in_at
    record.last_updated_at = checked_in_at
    record.status = status
    record.source = "scan"
    if record.note and "manual" in record.note.lower():
        record.note += " | Valid QR scan later replaced manual assumption."
    message = "Checked in successfully." if status == "present" else "Checked in successfully and marked late."
    return record, message, True


def apply_manual_override(record: AttendanceRecord, status: str, note: str, changed_at: datetime) -> AttendanceRecord:
    record.status = status
    record.source = "manual"
    record.last_updated_at = changed_at
    record.note = note.strip() or f"Manual override to {status}."
    if status in {"present", "late"} and record.first_checkin_at is None:
        record.first_checkin_at = changed_at
    return record


def finalize_absences(attendance: dict[str, AttendanceRecord], ended_at: datetime) -> None:
    for record in attendance.values():
        if record.status == "unmarked":
            record.status = "absent"
            record.source = "auto-finalized"
            record.last_updated_at = ended_at
            record.note = "No valid check-in before session end."
