"""Could-have: average severity per day over the last 30 days."""

from datetime import date, datetime

from app.schemas import SymptomCreate
from app.services import create_symptom_log, severity_trend

NOW = datetime(2026, 11, 25, 12, 0, 0)


def add(db, when, severity, patient_id="p1"):
    create_symptom_log(db, SymptomCreate(patient_id=patient_id, description="x", severity=severity, timestamp=when))


def test_window_covers_exactly_30_days_ending_today(db):
    trend = severity_trend(db, "p1", days=30, now=NOW)
    assert trend.start_date == date(2026, 10, 27)
    assert trend.end_date == date(2026, 11, 25)
    assert len(trend.points) == 30
    assert trend.points[0].date == trend.start_date
    assert trend.points[-1].date == trend.end_date


def test_averages_multiple_logs_on_the_same_day(db):
    add(db, datetime(2026, 11, 20, 8, 0), 2)
    add(db, datetime(2026, 11, 20, 13, 0), 5)
    add(db, datetime(2026, 11, 20, 22, 0), 9)

    point = next(p for p in severity_trend(db, "p1", now=NOW).points if p.date == date(2026, 11, 20))

    assert point.average_severity == 5.33
    assert point.count == 3


def test_days_without_logs_are_null_not_zero(db):
    add(db, datetime(2026, 11, 20, 8, 0), 4)
    points = severity_trend(db, "p1", now=NOW).points
    empty = [p for p in points if p.date != date(2026, 11, 20)]
    assert all(p.average_severity is None and p.count == 0 for p in empty)


def test_logs_outside_the_window_are_excluded(db):
    add(db, datetime(2026, 10, 26, 23, 59), 10)  # one day before the window
    add(db, datetime(2026, 10, 27, 0, 0), 2)     # first moment of the window
    add(db, datetime(2026, 11, 25, 11, 0), 4)    # today, before "now"

    trend = severity_trend(db, "p1", now=NOW)

    assert trend.total_logs == 2
    assert trend.points[0].average_severity == 2
    assert trend.points[-1].average_severity == 4


def test_overall_average_uses_every_log_not_mean_of_daily_means(db):
    add(db, datetime(2026, 11, 20, 8, 0), 1)
    add(db, datetime(2026, 11, 20, 9, 0), 1)
    add(db, datetime(2026, 11, 20, 10, 0), 1)
    add(db, datetime(2026, 11, 21, 8, 0), 9)

    trend = severity_trend(db, "p1", now=NOW)

    # Mean of daily means would be (1 + 9) / 2 = 5; the true mean is 12 / 4 = 3.
    assert trend.overall_average == 3
    assert trend.total_logs == 4


def test_other_patients_do_not_affect_the_trend(db):
    add(db, datetime(2026, 11, 20, 8, 0), 2, patient_id="p1")
    add(db, datetime(2026, 11, 20, 8, 0), 10, patient_id="p2")
    assert severity_trend(db, "p1", now=NOW).overall_average == 2


def test_empty_history(db):
    trend = severity_trend(db, "p1", now=NOW)
    assert trend.overall_average is None
    assert trend.total_logs == 0
    assert len(trend.points) == 30


def test_trend_endpoint(client):
    client.post("/api/symptoms", json={"patient_id": "p1", "description": "x", "severity": 6})
    client.post("/api/symptoms", json={"patient_id": "p1", "description": "y", "severity": 8})

    body = client.get("/api/patients/p1/symptoms/trend").json()

    assert body["days"] == 30
    assert len(body["points"]) == 30
    assert body["points"][-1] == {"date": body["end_date"], "average_severity": 7.0, "count": 2}
    assert body["overall_average"] == 7.0


def test_trend_endpoint_rejects_bad_days(client):
    assert client.get("/api/patients/p1/symptoms/trend?days=0").status_code == 422
    assert client.get("/api/patients/p1/symptoms/trend?days=1000").status_code == 422
