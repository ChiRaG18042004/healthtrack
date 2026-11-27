"""Fill the database with a month of example symptoms for one patient.

Usage:  python -m scripts.seed_demo [patient-id]
Uses the same HEALTHTRACK_DATABASE_URL as the app (default: ./healthtrack.db).
"""

import os
import sys
from datetime import timedelta

from app.database import Base, build_engine, build_session_factory
from app.main import DEFAULT_DATABASE_URL
from app.schemas import SymptomCreate, utc_now
from app.services import create_symptom_log

SAMPLE = [
    # (days ago, description, severity)
    (28, "Mild headache in the morning", 3),
    (25, "Headache with nausea", 6),
    (21, "Migraine, sensitive to light", 8),
    (20, "Migraine eased after rest", 6),
    (16, "Dull headache", 5),
    (12, "Tension headache after work", 4),
    (9, "Headache after long screen time", 4),
    (6, "Tired, slight headache", 3),
    (3, "Back pain after the gym", 5),
    (1, "Mild headache", 2),
]


def main() -> None:
    patient_id = sys.argv[1] if len(sys.argv) > 1 else "patient-001"
    engine = build_engine(os.getenv("HEALTHTRACK_DATABASE_URL", DEFAULT_DATABASE_URL))
    Base.metadata.create_all(engine)
    session = build_session_factory(engine)()
    now = utc_now()
    try:
        for days_ago, description, severity in SAMPLE:
            create_symptom_log(
                session,
                SymptomCreate(
                    patient_id=patient_id,
                    description=description,
                    severity=severity,
                    timestamp=now - timedelta(days=days_ago, hours=3),
                ),
            )
    finally:
        session.close()
    print(f"Added {len(SAMPLE)} example symptoms for {patient_id}.")


if __name__ == "__main__":
    main()
