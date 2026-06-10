from datetime import datetime

from app.services.sensors import build_reading


def test_build_reading_marks_good_condition() -> None:
    reading = build_reading({'temperature_c': 22.3, 'humidity_pct': 45, 'air_quality_index': 34}, occurred_at=datetime(2026, 4, 19, 9, 0, 0), minute_mark=0, source='replay')
    assert reading.alert_level == 'good'
    assert reading.comfort_score >= 90


def test_build_reading_marks_poor_air_condition() -> None:
    reading = build_reading({'temperature_c': 26.1, 'humidity_pct': 54, 'air_quality_index': 112}, occurred_at=datetime(2026, 4, 19, 9, 5, 0), minute_mark=5, source='replay')
    assert reading.alert_level == 'poor'
    assert 'ventilation concern' in reading.detail.lower() or 'ventilation concern' in reading.headline.lower()


def test_build_reading_handles_missing_sensor_data() -> None:
    reading = build_reading({}, occurred_at=datetime(2026, 4, 19, 9, 2, 0), minute_mark=2, source='live')
    assert reading.alert_level == 'missing'
    assert reading.headline == 'Sensor feed unavailable'
