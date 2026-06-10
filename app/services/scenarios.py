from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.models import Student


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
SCENARIOS_DIR = DATA_DIR / "scenarios"
LIVE_FEED_DIR = DATA_DIR / "live_feed"
ROSTER_FILE = DATA_DIR / "roster.json"


def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_roster() -> list[Student]:
    raw = _read_json(ROSTER_FILE)
    return [Student(student_id=item["student_id"], full_name=item["full_name"], homeroom=item.get("homeroom", "9A")) for item in raw]


def load_scenario_ids() -> list[str]:
    return sorted(path.stem for path in SCENARIOS_DIR.glob("*.json"))


def load_scenario(scenario_id: str) -> dict[str, Any]:
    path = SCENARIOS_DIR / f"{scenario_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Scenario not found: {scenario_id}")
    data = _read_json(path)
    data.setdefault("id", scenario_id)
    data.setdefault("attendance_events", [])
    data.setdefault("environment", [])
    data.setdefault("replay_seconds_per_minute", 1.5)
    return data


def list_scenarios() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for scenario_id in load_scenario_ids():
        scenario = load_scenario(scenario_id)
        items.append({
            "id": scenario["id"],
            "label": scenario.get("label", scenario_id.replace("-", " ").title()),
            "description": scenario.get("description", ""),
            "session_name": scenario.get("session_name", "Class session"),
            "classroom_label": scenario.get("classroom_label", "Almaty classroom"),
            "duration_minutes": scenario.get("duration_minutes", 40),
            "replay_seconds_per_minute": scenario.get("replay_seconds_per_minute", 1.5),
        })
    return items


def load_live_stub() -> dict[str, Any] | None:
    candidate = LIVE_FEED_DIR / "latest.json"
    if not candidate.exists():
        return None
    return _read_json(candidate)
