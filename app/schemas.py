from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

DESCRIPTION_MAX_LENGTH = 500
PATIENT_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
FUTURE_TOLERANCE = timedelta(minutes=5)

PatientId = Annotated[str, Field(pattern=PATIENT_ID_PATTERN, examples=["patient-001"])]


def to_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class SymptomCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    patient_id: PatientId
    description: str = Field(max_length=DESCRIPTION_MAX_LENGTH)
    severity: int = Field(strict=True, ge=1, le=10)
    timestamp: datetime | None = None

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("Description must not be empty.")
        return value

    @field_validator("timestamp")
    @classmethod
    def timestamp_not_in_future(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        value = to_utc_naive(value)
        if value > utc_now() + FUTURE_TOLERANCE:
            raise ValueError("Timestamp cannot be in the future.")
        return value


class SymptomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    description: str
    severity: int
    timestamp: datetime

    @field_serializer("timestamp")
    def serialize_timestamp(self, value: datetime) -> str:
        return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


T = TypeVar("T")


class SuccessResponse(BaseModel, Generic[T]):
    status: str = "success"
    message: str
    data: T


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
    errors: list[ErrorDetail] = []


class DailyAverage(BaseModel):
    date: date
    average_severity: float | None
    count: int


class TrendOut(BaseModel):
    patient_id: str
    days: int
    start_date: date
    end_date: date
    overall_average: float | None
    total_logs: int
    points: list[DailyAverage]