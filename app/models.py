from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass(slots=True)
class Student:
    student_id: str
    full_name: str
    homeroom: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            "homeroom": self.homeroom,
        }


@dataclass(slots=True)
class AttendanceRecord:
    student_id: str
    status: str = "unmarked"
    source: str = "pending"
    first_checkin_at: Optional[datetime] = None
    last_updated_at: Optional[datetime] = None
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": self.student_id,
            "status": self.status,
            "source": self.source,
            "first_checkin_at": self.first_checkin_at.isoformat() if self.first_checkin_at else None,
            "last_updated_at": self.last_updated_at.isoformat() if self.last_updated_at else None,
            "note": self.note,
        }


@dataclass(slots=True)
class SensorReading:
    occurred_at: datetime
    minute_mark: int
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    air_quality_index: Optional[float] = None
    source: str = "replay"
    alert_level: str = "good"
    headline: str = "Comfort is stable"
    detail: str = "Conditions look comfortable."
    comfort_score: float = 100.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "occurred_at": self.occurred_at.isoformat(),
            "minute_mark": self.minute_mark,
            "temperature_c": self.temperature_c,
            "humidity_pct": self.humidity_pct,
            "air_quality_index": self.air_quality_index,
            "source": self.source,
            "alert_level": self.alert_level,
            "headline": self.headline,
            "detail": self.detail,
            "comfort_score": round(self.comfort_score, 1),
        }


@dataclass(slots=True)
class AlertEvent:
    occurred_at: datetime
    level: str
    headline: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "occurred_at": self.occurred_at.isoformat(),
            "level": self.level,
            "headline": self.headline,
            "detail": self.detail,
        }


@dataclass(slots=True)
class SessionState:
    session_id: str
    session_name: str
    mode: str
    scenario_id: str | None
    classroom_label: str
    late_after_minutes: int
    started_at: datetime
    qr_secret: str
    replay_seconds_per_minute: float = 1.5
    ended_at: Optional[datetime] = None
    status: str = "active"
    attendance: dict[str, AttendanceRecord] = field(default_factory=dict)
    readings: list[SensorReading] = field(default_factory=list)
    alerts: list[AlertEvent] = field(default_factory=list)
    processed_env_points: set[int] = field(default_factory=set)
    processed_attendance_events: set[int] = field(default_factory=set)
    teacher_note: str = ""
    missing_reading_logged: bool = False
