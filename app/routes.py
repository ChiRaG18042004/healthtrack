from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app import services
from app.database import get_db
from app.schemas import (
    PATIENT_ID_PATTERN,
    ErrorResponse,
    SuccessResponse,
    SymptomCreate,
    SymptomOut,
    TrendOut,
)

router = APIRouter(prefix="/api", tags=["symptoms"])

DbSession = Annotated[Session, Depends(get_db)]
PatientIdPath = Annotated[str, Path(pattern=PATIENT_ID_PATTERN)]

VALIDATION_ERROR = {422: {"model": ErrorResponse}}


@router.post(
    "/symptoms",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[SymptomOut],
    responses=VALIDATION_ERROR,
    summary="Log a new symptom",
)
def create_symptom(payload: SymptomCreate, db: DbSession) -> SuccessResponse[SymptomOut]:
    log = services.create_symptom_log(db, payload)
    return SuccessResponse(
        message="Symptom logged successfully.",
        data=SymptomOut.model_validate(log),
    )


@router.get(
    "/patients/{patient_id}/symptoms",
    response_model=list[SymptomOut],
    responses=VALIDATION_ERROR,
    summary="List a patient's symptoms, oldest first",
)
def list_symptoms(patient_id: PatientIdPath, db: DbSession) -> list[SymptomOut]:
    # An unknown patient simply has no logs, so we return [] instead of 404.
    logs = services.list_symptom_logs(db, patient_id)
    return [SymptomOut.model_validate(log) for log in logs]


@router.get(
    "/patients/{patient_id}/symptoms/trend",
    response_model=TrendOut,
    responses=VALIDATION_ERROR,
    summary="Average severity per day over the last N days",
)
def symptom_trend(
    patient_id: PatientIdPath,
    db: DbSession,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
) -> TrendOut:
    return services.severity_trend(db, patient_id, days)