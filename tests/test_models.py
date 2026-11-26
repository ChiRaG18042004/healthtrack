"""Requirement 1: the data model stores and retrieves symptom logs."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import SymptomLog
from app.schemas import SymptomCreate, utc_now
from app.services import create_symptom_log, list_symptom_logs


def test_stores_and_retrieves_five_logs_with_unique_timestamps(db):
    base = datetime(2026, 11, 1, 9, 0, 0)
    for i in range(5):
        create_symptom_log(
            db,
            SymptomCreate(
                patient_id="patient-001",
                description=f"Symptom {i}",
                severity=i + 1,
                timestamp=base + timedelta(hours=i),
            ),
        )

    logs = list_symptom_logs(db, "patient-001")

    assert len(logs) == 5
    assert len({log.timestamp for log in logs}) == 5
    assert [log.description for log in logs] == [f"Symptom {i}" for i in range(5)]
    assert [log.severity for log in logs] == [1, 2, 3, 4, 5]
    assert all(log.patient_id == "patient-001" for log in logs)
    assert all(log.id is not None for log in logs)


def test_logs_are_scoped_to_their_patient(db):
    for patient in ("alice", "bob", "alice"):
        create_symptom_log(db, SymptomCreate(patient_id=patient, description="Cough", severity=3))

    assert len(list_symptom_logs(db, "alice")) == 2
    assert len(list_symptom_logs(db, "bob")) == 1
    assert list_symptom_logs(db, "nobody") == []


def test_timestamp_defaults_to_now(db):
    before = utc_now() - timedelta(seconds=1)
    log = create_symptom_log(db, SymptomCreate(patient_id="p1", description="Cough", severity=3))
    assert before <= log.timestamp <= utc_now() + timedelta(seconds=1)


@pytest.mark.parametrize("severity", [0, 11])
def test_database_rejects_out_of_range_severity(db, severity):
    # Bypasses the API on purpose: the CHECK constraint is the last line of defence.
    db.add(SymptomLog(patient_id="p1", description="x", severity=severity, timestamp=datetime(2026, 1, 1)))
    with pytest.raises(IntegrityError):
        db.commit()


def test_database_rejects_blank_description(db):
    db.add(SymptomLog(patient_id="p1", description="   ", severity=5, timestamp=datetime(2026, 1, 1)))
    with pytest.raises(IntegrityError):
        db.commit()
