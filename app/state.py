from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from threading import RLock
from typing import Any
from uuid import uuid4

from app.models import AlertEvent, SessionState
from app.services.attendance import apply_manual_override, apply_scan, build_attendance_map, finalize_absences
from app.services.qr_tokens import WINDOW_SECONDS, build_checkin_url, build_token, verify_token
from app.services.reporting import build_report
from app.services.scenarios import load_live_stub, load_roster, load_scenario, list_scenarios
from app.services.sensors import build_reading


class AppStore:
    def __init__(self) -> None:
        self._lock = RLock()
        self.roster = load_roster()
        self.roster_lookup = {student.student_id: student for student in self.roster}
        self.scenario_meta = list_scenarios()
        self.scenarios = {item["id"]: load_scenario(item["id"]) for item in self.scenario_meta}
        self.session: SessionState | None = None
        self.live_payload: dict[str, Any] | None = None

    def _append_alert_if_needed(self, session: SessionState, reading) -> None:
        if reading.alert_level == "good":
            return
        if session.alerts:
            latest = session.alerts[-1]
            if latest.level == reading.alert_level and latest.headline == reading.headline and abs((reading.occurred_at - latest.occurred_at).total_seconds()) < 90:
                return
        session.alerts.append(AlertEvent(occurred_at=reading.occurred_at, level=reading.alert_level, headline=reading.headline, detail=reading.detail))

    def _append_reading(self, session: SessionState, reading) -> None:
        if session.readings:
            latest = session.readings[-1]
            if latest.minute_mark == reading.minute_mark and latest.temperature_c == reading.temperature_c and latest.humidity_pct == reading.humidity_pct and latest.air_quality_index == reading.air_quality_index and latest.alert_level == reading.alert_level:
                return
        session.readings.append(reading)
        self._append_alert_if_needed(session, reading)

    def _replay_minute(self, session: SessionState, now: datetime) -> int:
        elapsed_seconds = max((now - session.started_at).total_seconds(), 0)
        seconds_per_minute = max(session.replay_seconds_per_minute, 0.5)
        return int(elapsed_seconds / seconds_per_minute)

    def _process_replay(self, session: SessionState, now: datetime) -> None:
        if session.scenario_id is None:
            return
        scenario = self.scenarios[session.scenario_id]
        current_minute = self._replay_minute(session, now)
        for index, point in enumerate(scenario.get('environment', [])):
            if index in session.processed_env_points:
                continue
            point_minute = int(point.get('minute', 0))
            if point_minute <= current_minute:
                occurred_at = session.started_at + timedelta(minutes=point_minute)
                self._append_reading(session, build_reading(point, occurred_at=occurred_at, minute_mark=point_minute, source='replay'))
                session.processed_env_points.add(index)
        for index, event in enumerate(scenario.get('attendance_events', [])):
            if index in session.processed_attendance_events:
                continue
            event_minute = int(event.get('minute', 0))
            if event_minute <= current_minute:
                student_id = event.get('student_id', '')
                if student_id in session.attendance:
                    checked_at = session.started_at + timedelta(minutes=event_minute)
                    apply_scan(session.attendance[student_id], started_at=session.started_at, checked_in_at=checked_at, late_after_minutes=session.late_after_minutes)
                session.processed_attendance_events.add(index)

    def _apply_live_payload_to_session(self, session: SessionState) -> None:
        payload = self.live_payload or load_live_stub()
        if payload is None:
            if not session.missing_reading_logged:
                self._append_reading(session, build_reading({}, occurred_at=session.started_at, minute_mark=0, source='live'))
                session.missing_reading_logged = True
            return
        timestamp_text = payload.get('occurred_at')
        try:
            occurred_at = datetime.fromisoformat(timestamp_text) if timestamp_text else datetime.now()
        except ValueError:
            occurred_at = datetime.now()
        minute_mark = max(int((occurred_at - session.started_at).total_seconds() / 60), 0)
        self._append_reading(session, build_reading(payload, occurred_at=occurred_at, minute_mark=minute_mark, source=payload.get('source', 'live')))

    def _refresh(self, now: datetime) -> None:
        if self.session is None or self.session.status != 'active':
            return
        if self.session.mode == 'replay':
            self._process_replay(self.session, now)
        else:
            self._apply_live_payload_to_session(self.session)

    def start_session(self, session_name: str, mode: str, scenario_id: str | None, late_after_minutes: int, teacher_note: str = '') -> tuple[bool, str]:
        with self._lock:
            if self.session is not None and self.session.status == 'active':
                return False, 'A session is already active. End or reset it before starting another one.'
            if mode not in {'replay', 'live'}:
                return False, 'Unsupported session mode.'
            if mode == 'replay' and not scenario_id:
                return False, 'Replay mode needs a scenario.'
            scenario = self.scenarios.get(scenario_id) if scenario_id else None
            final_name = (session_name or (scenario.get('session_name') if scenario else '9A Classroom Session')).strip()
            classroom_label = (scenario.get('classroom_label') if scenario else 'Алматы • Classroom demo').strip()
            replay_seconds_per_minute = float(scenario.get('replay_seconds_per_minute', 1.5)) if scenario else 1.5
            now = datetime.now()
            self.session = SessionState(
                session_id=uuid4().hex[:8],
                session_name=final_name,
                mode=mode,
                scenario_id=scenario_id,
                classroom_label=classroom_label,
                late_after_minutes=max(1, min(int(late_after_minutes), 60)),
                started_at=now,
                qr_secret=secrets.token_hex(16),
                replay_seconds_per_minute=replay_seconds_per_minute,
                attendance=build_attendance_map(self.roster),
                teacher_note=teacher_note.strip(),
            )
            self._refresh(now)
            return True, f"Session '{final_name}' started in {mode} mode."

    def end_session(self) -> tuple[bool, str]:
        with self._lock:
            if self.session is None:
                return False, 'No session has started yet.'
            if self.session.status != 'active':
                return False, 'The session has already ended.'
            now = datetime.now()
            self._refresh(now)
            finalize_absences(self.session.attendance, now)
            self.session.ended_at = now
            self.session.status = 'ended'
            return True, 'Session ended. Final report is ready.'

    def reset_session(self) -> tuple[bool, str]:
        with self._lock:
            self.session = None
            return True, 'Session reset. Dashboard is ready for the next class.'

    def manual_override(self, student_id: str, status: str, note: str = '') -> tuple[bool, str]:
        with self._lock:
            if self.session is None:
                return False, 'No session is available to edit.'
            if student_id not in self.session.attendance:
                return False, 'Unknown student ID.'
            if status not in {'present', 'late', 'absent'}:
                return False, 'Unsupported attendance status.'
            changed_at = datetime.now()
            self._refresh(changed_at)
            apply_manual_override(self.session.attendance[student_id], status, note, changed_at)
            if self.session.status == 'active':
                return True, f"{self.roster_lookup[student_id].full_name} marked {status}."
            return True, f"Corrected final report: {self.roster_lookup[student_id].full_name} is {status}."

    def submit_scan(self, student_id: str, token: str) -> tuple[bool, str]:
        with self._lock:
            if self.session is None:
                return False, 'No active session.'
            if self.session.status != 'active':
                return False, 'Session has already ended. Scans are closed.'
            if student_id not in self.session.attendance:
                return False, 'Unknown student ID.'
            now = datetime.now()
            self._refresh(now)
            is_valid, message = verify_token(self.session.session_id, self.session.qr_secret, token, now.timestamp())
            if not is_valid:
                return False, message
            _, result_message, _changed = apply_scan(self.session.attendance[student_id], started_at=self.session.started_at, checked_in_at=now, late_after_minutes=self.session.late_after_minutes)
            return True, f"{self.roster_lookup[student_id].full_name}: {result_message}"

    def simulate_scan(self, student_id: str) -> tuple[bool, str]:
        with self._lock:
            if self.session is None:
                return False, 'No active session.'
            token = build_token(self.session.session_id, self.session.qr_secret, datetime.now().timestamp())
        return self.submit_scan(student_id, token)

    def ingest_live_reading(self, payload: dict[str, Any]) -> tuple[bool, str]:
        with self._lock:
            self.live_payload = payload
            if self.session is not None and self.session.status == 'active' and self.session.mode == 'live':
                self._apply_live_payload_to_session(self.session)
                return True, 'Live reading accepted and added to the active session.'
            return True, 'Live reading buffered; it will be used when a live session is active.'

    def dashboard_state(self, base_url: str) -> dict[str, Any]:
        with self._lock:
            now = datetime.now()
            self._refresh(now)
            report = build_report(self.session, self.roster_lookup)
            session = self.session
            latest = session.readings[-1].to_dict() if session and session.readings else None
            banner = {
                'level': latest['alert_level'] if latest else 'good',
                'headline': latest['headline'] if latest else 'Ready for the next class',
                'detail': latest['detail'] if latest else 'Start a session to begin attendance and environment tracking.',
            }
            session_payload = None
            rows = []
            if session is not None:
                now_ts = now.timestamp()
                token = build_token(session.session_id, session.qr_secret, now_ts) if session.status == 'active' else None
                session_payload = {
                    'session_id': session.session_id,
                    'session_name': session.session_name,
                    'classroom_label': session.classroom_label,
                    'mode': session.mode,
                    'scenario_id': session.scenario_id,
                    'status': session.status,
                    'started_at': session.started_at.isoformat(),
                    'ended_at': session.ended_at.isoformat() if session.ended_at else None,
                    'late_after_minutes': session.late_after_minutes,
                    'token': token,
                    'checkin_url': build_checkin_url(base_url, session.session_id, token) if token else None,
                    'qr_image_url': f"/api/qr.png?sid={session.session_id}&token={token}" if token else None,
                    'qr_refresh_in': WINDOW_SECONDS - (int(now_ts) % WINDOW_SECONDS) if token else None,
                    'teacher_note': session.teacher_note,
                }
                for student in self.roster:
                    record = session.attendance[student.student_id]
                    rows.append({
                        'student_id': student.student_id,
                        'full_name': student.full_name,
                        'homeroom': student.homeroom,
                        'status': record.status,
                        'source': record.source,
                        'first_checkin_at': record.first_checkin_at.strftime('%H:%M') if record.first_checkin_at else '—',
                        'note': record.note,
                    })
            else:
                for student in self.roster:
                    rows.append({
                        'student_id': student.student_id,
                        'full_name': student.full_name,
                        'homeroom': student.homeroom,
                        'status': 'unmarked',
                        'source': 'pending',
                        'first_checkin_at': '—',
                        'note': '',
                    })
            return {
                'session': session_payload,
                'report': report,
                'latest_reading': latest,
                'banner': banner,
                'roster': rows,
                'alerts': [alert.to_dict() for alert in (session.alerts[-6:] if session else [])],
                'scenarios': self.scenario_meta,
            }

    def current_report(self) -> dict[str, Any]:
        with self._lock:
            self._refresh(datetime.now())
            return build_report(self.session, self.roster_lookup)


store = AppStore()
