from __future__ import annotations

from collections import Counter
from datetime import datetime
from statistics import mean
from typing import Any

from app.models import AttendanceRecord, SensorReading, SessionState, Student


def format_clock(value: datetime | None) -> str:
    return value.strftime("%H:%M") if value else "—"


def attendance_totals(attendance: dict[str, AttendanceRecord]) -> dict[str, int]:
    counter = Counter(record.status for record in attendance.values())
    return {
        "present": counter.get("present", 0),
        "late": counter.get("late", 0),
        "absent": counter.get("absent", 0),
        "unmarked": counter.get("unmarked", 0),
        "total": len(attendance),
    }


def find_worst_reading(readings: list[SensorReading]) -> SensorReading | None:
    return min(readings, key=lambda item: (item.comfort_score, item.minute_mark)) if readings else None


def build_comfort_summary(readings: list[SensorReading]) -> tuple[str, str, str, list[str]]:
    if not readings:
        return (
            "No classroom condition data was captured.",
            "No environment data",
            "Keep attendance active, but connect the live sensor or use a replay scenario for comfort insights.",
            ["No readings captured"],
        )
    level_counter = Counter(reading.alert_level for reading in readings)
    valid_temp = [r.temperature_c for r in readings if r.temperature_c is not None]
    valid_humidity = [r.humidity_pct for r in readings if r.humidity_pct is not None]
    valid_air = [r.air_quality_index for r in readings if r.air_quality_index is not None]
    notes: list[str] = []
    if valid_temp:
        notes.append(f"Average temperature {mean(valid_temp):.1f}°C")
    if valid_humidity:
        notes.append(f"Average humidity {mean(valid_humidity):.0f}%")
    if valid_air:
        notes.append(f"Average air-quality index {mean(valid_air):.0f}")
    if level_counter.get("missing"):
        notes.append(f"{level_counter['missing']} partial or missing sensor intervals")
    worst = find_worst_reading(readings)
    if worst is None:
        return (
            "Environment data was incomplete.",
            "No clear worst period",
            "Reconnect the environment sensor before depending on comfort conclusions.",
            notes,
        )
    worst_text = f"{format_clock(worst.occurred_at)} — {worst.headline.lower()}" if worst.alert_level != "missing" else f"{format_clock(worst.occurred_at)} — sensor feed unavailable"
    poor_count = level_counter.get("poor", 0)
    watch_count = level_counter.get("watch", 0)
    missing_count = level_counter.get("missing", 0)
    if poor_count:
        if any((reading.air_quality_index or 0) > 60 for reading in readings):
            summary = "Classroom comfort started acceptable but ventilation became a concern during the lesson. This could reduce focus if the room stays closed."
            recommendation = "Open windows or increase ventilation before the middle of class; the air-quality trend became the main risk."
        else:
            summary = "The room became uncomfortable during the lesson, mainly because temperature drifted too far from the target range."
            recommendation = "Adjust heating or cooling before the next lesson and recheck the room after 10 minutes."
    elif watch_count:
        summary = "The room stayed usable, but there were early comfort signals worth watching before they become distracting."
        recommendation = "Plan a short ventilation or comfort check mid-class if this pattern repeats."
    elif missing_count:
        summary = "Attendance tracking worked, but environment data was only partially available, so comfort conclusions are limited."
        recommendation = "Reconnect the sensor feed or use the bundled live stub before the next demo."
    else:
        summary = "The classroom stayed comfortable throughout the session with no clear comfort or ventilation problem."
        recommendation = "No immediate action needed; current classroom setup looks ready for the next lesson."
    return summary, worst_text, recommendation, notes


def build_report(session: SessionState | None, roster_lookup: dict[str, Student]) -> dict[str, Any]:
    if session is None:
        return {
            "has_session": False,
            "status": "idle",
            "title": "No session yet",
            "attendance_rate": 0,
            "counts": {"present": 0, "late": 0, "absent": 0, "unmarked": 0, "total": 0},
            "absent_students": [],
            "late_students": [],
            "comfort_summary": "Start a session to generate a report.",
            "worst_period": "—",
            "recommendation": "—",
            "notes": [],
            "timeline": [],
            "alert_timeline": [],
        }
    counts = attendance_totals(session.attendance)
    attended = counts["present"] + counts["late"]
    attendance_rate = round((attended / counts["total"] * 100) if counts["total"] else 0, 1)
    absent_students = [{"student_id": sid, "full_name": roster_lookup[sid].full_name} for sid, record in session.attendance.items() if record.status == "absent" and sid in roster_lookup]
    late_students = [{"student_id": sid, "full_name": roster_lookup[sid].full_name, "first_checkin_at": format_clock(record.first_checkin_at)} for sid, record in session.attendance.items() if record.status == "late" and sid in roster_lookup]
    comfort_summary, worst_period, recommendation, notes = build_comfort_summary(session.readings)
    timeline = [{
        "label": format_clock(reading.occurred_at),
        "minute_mark": reading.minute_mark,
        "temperature_c": reading.temperature_c,
        "humidity_pct": reading.humidity_pct,
        "air_quality_index": reading.air_quality_index,
        "alert_level": reading.alert_level,
        "comfort_score": reading.comfort_score,
    } for reading in session.readings]
    alert_timeline = [{"label": format_clock(alert.occurred_at), "level": alert.level, "headline": alert.headline, "detail": alert.detail} for alert in session.alerts]
    return {
        "has_session": True,
        "status": session.status,
        "title": session.session_name,
        "session_name": session.session_name,
        "classroom_label": session.classroom_label,
        "mode": session.mode,
        "scenario_id": session.scenario_id,
        "started_at": session.started_at.isoformat(),
        "ended_at": session.ended_at.isoformat() if session.ended_at else None,
        "started_clock": format_clock(session.started_at),
        "ended_clock": format_clock(session.ended_at),
        "attendance_rate": attendance_rate,
        "counts": counts,
        "absent_students": absent_students,
        "late_students": late_students,
        "comfort_summary": comfort_summary,
        "worst_period": worst_period,
        "recommendation": recommendation,
        "notes": notes,
        "timeline": timeline,
        "alert_timeline": alert_timeline,
        "teacher_note": session.teacher_note,
    }


def report_as_text(report: dict[str, Any]) -> str:
    lines = [
        f"Classroom Guardian Report — {report.get('session_name', 'No session')}",
        f"Classroom: {report.get('classroom_label', '—')}",
        f"Mode: {report.get('mode', '—')}",
        f"Attendance rate: {report.get('attendance_rate', 0)}%",
        f"Present: {report['counts']['present']} | Late: {report['counts']['late']} | Absent: {report['counts']['absent']} | Total: {report['counts']['total']}",
        f"Comfort summary: {report.get('comfort_summary', '—')}",
        f"Worst period: {report.get('worst_period', '—')}",
        f"Recommendation: {report.get('recommendation', '—')}",
    ]
    absent = report.get('absent_students', [])
    late = report.get('late_students', [])
    lines.append('Absent students: ' + (', '.join(item['full_name'] for item in absent) if absent else 'None'))
    lines.append('Late students: ' + (', '.join(item['full_name'] for item in late) if late else 'None'))
    notes = report.get('notes', [])
    if notes:
        lines.append('Notes: ' + ' | '.join(notes))
    return "\n".join(lines) + "\n"
