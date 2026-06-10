from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from app.models import SensorReading

TEMP_GOOD_MIN = 20.0
TEMP_GOOD_MAX = 26.0
TEMP_WATCH_MIN = 18.0
TEMP_WATCH_MAX = 28.0
HUMIDITY_GOOD_MIN = 30.0
HUMIDITY_GOOD_MAX = 60.0
AIR_GOOD_MAX = 40.0
AIR_WATCH_MAX = 60.0


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def classify_air(air_quality_index: Optional[float]) -> tuple[str, str]:
    if air_quality_index is None:
        return "missing", "Air-quality trend unavailable"
    if air_quality_index <= AIR_GOOD_MAX:
        return "good", "Air quality trend looks good"
    if air_quality_index <= AIR_WATCH_MAX:
        return "watch", "Ventilation should be watched"
    return "poor", "Ventilation concern detected"


def classify_temperature(temperature_c: Optional[float]) -> tuple[str, str]:
    if temperature_c is None:
        return "good", "Temperature unavailable"
    if TEMP_GOOD_MIN <= temperature_c <= TEMP_GOOD_MAX:
        return "good", "Temperature comfortable"
    if TEMP_WATCH_MIN <= temperature_c <= TEMP_WATCH_MAX:
        return "watch", "Temperature drifting"
    return "poor", "Temperature likely distracting"


def classify_humidity(humidity_pct: Optional[float]) -> tuple[str, str]:
    if humidity_pct is None:
        return "good", "Humidity unavailable"
    if HUMIDITY_GOOD_MIN <= humidity_pct <= HUMIDITY_GOOD_MAX:
        return "good", "Humidity stable"
    return "watch", "Humidity outside comfort range"


def comfort_score(temperature_c: Optional[float], humidity_pct: Optional[float], air_quality_index: Optional[float]) -> float:
    score = 100.0
    if temperature_c is not None:
        if temperature_c < TEMP_GOOD_MIN:
            score -= (TEMP_GOOD_MIN - temperature_c) * 7
        elif temperature_c > TEMP_GOOD_MAX:
            score -= (temperature_c - TEMP_GOOD_MAX) * 7
    else:
        score -= 5
    if humidity_pct is not None:
        if humidity_pct < HUMIDITY_GOOD_MIN:
            score -= (HUMIDITY_GOOD_MIN - humidity_pct) * 0.6
        elif humidity_pct > HUMIDITY_GOOD_MAX:
            score -= (humidity_pct - HUMIDITY_GOOD_MAX) * 0.6
    else:
        score -= 3
    if air_quality_index is not None:
        if air_quality_index > AIR_GOOD_MAX:
            score -= (air_quality_index - AIR_GOOD_MAX) * 1.2
    else:
        score -= 12
    return round(clamp(score, 0.0, 100.0), 1)


def build_reading(data: dict[str, Any], occurred_at: datetime, minute_mark: int, source: str) -> SensorReading:
    temp = data.get("temperature_c")
    humidity = data.get("humidity_pct")
    air = data.get("air_quality_index")
    air_level, air_msg = classify_air(air)
    temp_level, temp_msg = classify_temperature(temp)
    humidity_level, humidity_msg = classify_humidity(humidity)
    levels = [air_level, temp_level, humidity_level]
    if all(metric is None for metric in (temp, humidity, air)):
        alert_level = "missing"
        headline = "Sensor feed unavailable"
        detail = "Attendance still works, but environment insights are limited until data returns."
    elif "poor" in levels:
        alert_level = "poor"
        headline = air_msg if air_level == "poor" else temp_msg
        detail = "Air-quality trend suggests ventilation concern." if air_level == "poor" else "Temperature may be distracting students."
    elif "watch" in levels:
        alert_level = "watch"
        headline = air_msg if air_level == "watch" else (temp_msg if temp_level == "watch" else humidity_msg)
        if air_level == "watch":
            detail = "Conditions are still workable, but a ventilation break may help soon."
        elif temp_level == "watch":
            detail = "Room comfort is drifting and may affect concentration later in class."
        else:
            detail = "Humidity moved outside the ideal comfort zone."
    else:
        alert_level = "good"
        headline = "Comfort is stable"
        detail = "Temperature and air quality look suitable for learning right now."
    return SensorReading(
        occurred_at=occurred_at,
        minute_mark=minute_mark,
        temperature_c=temp,
        humidity_pct=humidity,
        air_quality_index=air,
        source=source,
        alert_level=alert_level,
        headline=headline,
        detail=detail,
        comfort_score=comfort_score(temp, humidity, air),
    )
