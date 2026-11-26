"""Requirements 2 and 3: submitting and retrieving symptoms over HTTP."""

from datetime import datetime, timedelta, timezone

import pytest


def post(client, **overrides):
    body = {"patient_id": "patient-001", "description": "Headache", "severity": 5}
    body.update(overrides)
    return client.post("/api/symptoms", json=body)


# ---------- POST /api/symptoms: success ----------


def test_valid_entry_returns_success_message(client):
    response = post(client, timestamp="2026-11-20T10:00:00Z")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "success"
    assert body["message"] == "Symptom logged successfully."
    assert body["data"] == {
        "id": 1,
        "patient_id": "patient-001",
        "description": "Headache",
        "severity": 5,
        "timestamp": "2026-11-20T10:00:00Z",
    }


@pytest.mark.parametrize("severity", [1, 10])
def test_severity_boundaries_are_accepted(client, severity):
    assert post(client, severity=severity).status_code == 201


def test_description_is_trimmed(client):
    response = post(client, description="  Sore throat  ")
    assert response.json()["data"]["description"] == "Sore throat"


def test_timestamp_with_offset_is_stored_as_utc(client):
    response = post(client, timestamp="2026-11-20T10:00:00+05:30")
    assert response.json()["data"]["timestamp"] == "2026-11-20T04:30:00Z"


def test_missing_timestamp_defaults_to_now(client):
    response = post(client)
    stored = datetime.fromisoformat(response.json()["data"]["timestamp"].replace("Z", "+00:00"))
    assert abs(stored - datetime.now(timezone.utc)) < timedelta(seconds=5)


# ---------- POST /api/symptoms: validation errors ----------


def assert_error(response, field, message):
    assert response.status_code == 422
    body = response.json()
    assert body["status"] == "error"
    assert {"field": field, "message": message} in body["errors"]


@pytest.mark.parametrize("description", ["", "   ", "\n\t"])
def test_empty_description_is_rejected(client, description):
    assert_error(post(client, description=description), "description", "Description must not be empty.")


def test_missing_description_is_rejected(client):
    response = client.post("/api/symptoms", json={"patient_id": "p1", "severity": 5})
    assert_error(response, "description", "Description is required.")


@pytest.mark.parametrize("severity", [0, 11, -3, 100])
def test_out_of_range_severity_is_rejected(client, severity):
    assert_error(post(client, severity=severity), "severity", "Severity must be between 1 and 10.")


@pytest.mark.parametrize("severity", [5.5, "7", True, None])
def test_non_integer_severity_is_rejected(client, severity):
    assert_error(post(client, severity=severity), "severity", "Severity must be a whole number between 1 and 10.")


def test_overlong_description_is_rejected(client):
    assert_error(post(client, description="x" * 501), "description", "Description must be at most 500 characters.")


@pytest.mark.parametrize("patient_id", ["", "has space", "a/b", "x" * 65, "<script>"])
def test_invalid_patient_id_is_rejected(client, patient_id):
    response = post(client, patient_id=patient_id)
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "patient_id"


def test_future_timestamp_is_rejected(client):
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert_error(post(client, timestamp=future), "timestamp", "Timestamp cannot be in the future.")


def test_unknown_fields_are_rejected(client):
    response = post(client, is_admin=True)
    assert response.status_code == 422


def test_malformed_json_is_rejected(client):
    response = client.post("/api/symptoms", content=b"{not json", headers={"Content-Type": "application/json"})
    assert_error(response, "body", "Request body is not valid JSON.")


def test_several_errors_are_reported_together(client):
    response = client.post("/api/symptoms", json={"patient_id": "p1", "description": "", "severity": 42})
    body = response.json()
    assert body["message"] == "Some fields are invalid."
    assert {e["field"] for e in body["errors"]} == {"description", "severity"}


def test_invalid_entry_is_not_stored(client):
    post(client, severity=99)
    assert client.get("/api/patients/patient-001/symptoms").json() == []


# ---------- GET /api/patients/{id}/symptoms ----------


def test_logs_are_returned_in_ascending_timestamp_order(client):
    # Inserted out of order on purpose.
    for ts in ["2026-11-05T08:00:00Z", "2026-11-01T08:00:00Z", "2026-11-03T08:00:00Z",
               "2026-11-02T08:00:00Z", "2026-11-04T08:00:00Z"]:
        post(client, timestamp=ts)

    logs = client.get("/api/patients/patient-001/symptoms").json()

    timestamps = [log["timestamp"] for log in logs]
    assert timestamps == sorted(timestamps)
    assert timestamps[0] == "2026-11-01T08:00:00Z"
    assert timestamps[-1] == "2026-11-05T08:00:00Z"


def test_equal_timestamps_keep_insertion_order(client):
    for description in ["first", "second", "third"]:
        post(client, description=description, timestamp="2026-11-01T08:00:00Z")
    logs = client.get("/api/patients/patient-001/symptoms").json()
    assert [log["description"] for log in logs] == ["first", "second", "third"]


def test_only_the_requested_patients_logs_are_returned(client):
    post(client, patient_id="alice")
    post(client, patient_id="bob")
    logs = client.get("/api/patients/alice/symptoms").json()
    assert [log["patient_id"] for log in logs] == ["alice"]


def test_unknown_patient_returns_empty_list(client):
    response = client.get("/api/patients/nobody/symptoms")
    assert response.status_code == 200
    assert response.json() == []


def test_invalid_patient_id_in_path_is_rejected(client):
    response = client.get("/api/patients/bad%20id/symptoms")
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "patient_id"


# ---------- Misc ----------


def test_health_check(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_frontend_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "HealthTrack" in response.text


def test_unexpected_errors_do_not_leak_details(app):
    from fastapi.testclient import TestClient

    @app.get("/api/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/boom")

    assert response.status_code == 500
    assert response.json()["status"] == "error"
    assert "secret" not in response.text
