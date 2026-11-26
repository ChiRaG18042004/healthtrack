from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SymptomLog
from app.schemas import DailyAverage, SymptomCreate, TrendOut, utc_now


def create_symptom_log(db: Session, payload: SymptomCreate) -> SymptomLog:
    log = SymptomLog(
        patient_id=payload.patient_id,
        description=payload.description,
        severity=payload.severity,
        timestamp=payload.timestamp or utc_now(),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def list_symptom_logs(db: Session, patient_id: str) -> list[SymptomLog]:
    stmt = (
        select(SymptomLog)
        .where(SymptomLog.patient_id == patient_id)
        .order_by(SymptomLog.timestamp.asc(), SymptomLog.id.asc())
    )
    return list(db.scalars(stmt))


def severity_trend(
    db: Session, patient_id: str, days: int = 30, now: datetime | None = None
) -> TrendOut:
    now = now or utc_now()
    end_date = now.date()
    start_date = end_date - timedelta(days=days - 1)
    window_start = datetime.combine(start_date, datetime.min.time())

    stmt = select(SymptomLog.timestamp, SymptomLog.severity).where(
        SymptomLog.patient_id == patient_id,
        SymptomLog.timestamp >= window_start,
        SymptomLog.timestamp <= now,
    )

    buckets: dict[date, list[int]] = defaultdict(list)
    for timestamp, severity in db.execute(stmt):
        buckets[timestamp.date()].append(severity)

    points = []
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        values = buckets.get(day, [])
        points.append(DailyAverage(date=day, average_severity=_mean(values), count=len(values)))

    all_values = [v for values in buckets.values() for v in values]
    return TrendOut(
        patient_id=patient_id,
        days=days,
        start_date=start_date,
        end_date=end_date,
        overall_average=_mean(all_values),
        total_logs=len(all_values),
        points=points,
    )


def _mean(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None