# Classroom Guardian MVP

Offline-first classroom dashboard for attendance and classroom comfort monitoring.

## What it does

- Starts a local class session
- Shows a rotating QR code tied to the active session
- Accepts student QR check-ins and rejects invalid, expired, or duplicate scans
- Lets the teacher override attendance to present, late, or absent
- Tracks classroom condition readings in the same dashboard
- Runs in one app with two modes:
  - Replay / simulation mode using scenario JSON
  - Live mode using the same UI and report pipeline
- Generates a clear final teacher report with attendance, comfort summary, worst period, and recommendation

## Stack

- Python
- FastAPI
- Jinja2 templates
- Vanilla JS
- In-memory MVP state
- JSON replay scenarios
- pytest for core logic

## Run

```bash
cd classroom-guardian-mvp
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000
```

For a LAN QR demo from another device on the same network:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open the app from your laptop using its LAN IP so the generated QR points to the reachable address.

## Test

```bash
pytest
```

## Demo flow

1. Open the dashboard.
2. Leave mode as Replay / simulation.
3. Pick Poor air quality or One late student.
4. Start the session.
5. Watch QR, attendance counts, and environment charts update in one dashboard.
6. Optionally use teacher override buttons or simulate extra scans.
7. End the session.
8. Open the printable report.

## Live mode today

The app already supports a local sensor bridge endpoint:

```text
POST /api/live-reading
```

Example payload:

```json
{
  "occurred_at": "2026-04-19T10:15:00",
  "temperature_c": 23.4,
  "humidity_pct": 44,
  "air_quality_index": 38,
  "source": "esp32-bridge"
}
```

You can also emulate a live sensor by copying `data/live_feed/latest.json.example` to `data/live_feed/latest.json` and editing the values.

## Notes for judges

- This MVP is intentionally honest: it uses an air-quality / IAQ-style trend and does not claim direct CO₂ measurement unless hardware truly provides it.
- Attendance is automatic-first with a teacher correction path, which is realistic for schools.
- The software is local-first and demo-safe, which matters in classrooms with weak or unstable internet.
