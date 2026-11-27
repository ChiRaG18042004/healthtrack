# HealthTrack

A small web app where a patient logs symptoms (what they feel, how bad it is on a 1-10 scale, and when), sees their history in a table, and sees how their average severity has changed over the last 30 days. Four summary tiles at the top show the 30-day average, the number of logs in 30 days, the latest severity and when they last logged. The goal is to give a doctor a clear, honest picture of how the patient has been doing between visits.

Built with **FastAPI**, **SQLite** (through SQLAlchemy 2.0), a **plain HTML/CSS/JS** frontend and **Chart.js**. Tested with **pytest** (52 tests).

![Demo screenshot](docs/screenshot.png)

**Demo video:** <!-- Raywant: paste the video link here after recording --> _TODO: add link_

## Run it

Requires Python 3.10 or newer.

```bash
git clone https://github.com/Raywantt/healthtrack.git   # TODO: confirm repo URL
cd healthtrack
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 for the app and http://127.0.0.1:8000/docs for the interactive API docs.

Optional, to have a month of example data to look at:

```bash
python -m scripts.seed_demo patient-001
```

Run the tests:

```bash
pytest
```

The database is a file called `healthtrack.db` in the folder you start the server from. To use a different one, set `HEALTHTRACK_DATABASE_URL` (any SQLAlchemy URL, e.g. `sqlite:///./other.db`).

## How each requirement is met

| Requirement | Where | Test |
|---|---|---|
| **Must:** data model with patient ID, description, severity 1-10, timestamp | `app/models.py` (`SymptomLog`) | `tests/test_models.py::test_stores_and_retrieves_five_logs_with_unique_timestamps` |
| **Must:** POST endpoint that validates input | `POST /api/symptoms`, rules in `app/schemas.py` (`SymptomCreate`) | `tests/test_api.py` (success and every error case) |
| **Must:** GET all logs for a patient, sorted ascending by timestamp | `GET /api/patients/{patient_id}/symptoms`, `app/services.py` (`list_symptom_logs`) | `test_logs_are_returned_in_ascending_timestamp_order` |
| **Should:** form and table, newest at the bottom | `static/index.html`, `static/app.js` (`renderTable`), the newly saved row is highlighted | checked in the browser (see demo) |
| **Should:** frontend error handling | `api()` in `static/app.js` | checked in the browser by stopping the server |
| **Could:** line chart of average severity over the last 30 days | `GET /api/patients/{patient_id}/symptoms/trend`, `severity_trend` in `app/services.py`, chart in `static/app.js` | `tests/test_trend.py` |

## API

| Method | Path | What it does |
|---|---|---|
| `POST` | `/api/symptoms` | Log a symptom. Returns `201` with a success message, or `422` with errors. |
| `GET` | `/api/patients/{patient_id}/symptoms` | All logs for one patient, oldest first. |
| `GET` | `/api/patients/{patient_id}/symptoms/trend?days=30` | Average severity for each day in the window. |
| `GET` | `/api/health` | Liveness check. |

**Success:**

```http
POST /api/symptoms
{"patient_id": "patient-001", "description": "Headache", "severity": 6, "timestamp": "2026-11-20T10:00:00Z"}

201 Created
{"status": "success", "message": "Symptom logged successfully.",
 "data": {"id": 1, "patient_id": "patient-001", "description": "Headache", "severity": 6, "timestamp": "2026-11-20T10:00:00Z"}}
```

**Error** (every error has the same shape, so the frontend handles them in one place):

```http
POST /api/symptoms
{"patient_id": "patient-001", "description": "   ", "severity": 11}

422 Unprocessable Entity
{"status": "error", "message": "Some fields are invalid.",
 "errors": [{"field": "description", "message": "Description must not be empty."},
            {"field": "severity", "message": "Severity must be between 1 and 10."}]}
```

**Validation rules**

- `description`: required, trimmed, must not be empty or only spaces, at most 500 characters.
- `severity`: a whole number from 1 to 10. `5.5`, `"7"` and `true` are rejected rather than silently converted.
- `patient_id`: 1-64 letters, digits, `-` or `_`. This keeps IDs safe to put in a URL.
- `timestamp`: optional ISO 8601. Defaults to now. Converted to UTC. Rejected if it is more than 5 minutes in the future.
- Unknown fields are rejected, so a typo like `severty` gives an error instead of being ignored.

## Testing

```bash
pytest          # 52 tests, runs in a few seconds
pytest -v       # see each test by name
```

Each test gets its own in-memory SQLite database through the `create_app(database_url)` factory (`tests/conftest.py`), so tests are independent and never touch `healthtrack.db`.

| File | What it covers |
|---|---|
| `tests/test_models.py` | Storing and reading back 5 logs with unique timestamps for one patient, patient scoping, default timestamp, and the database `CHECK` constraints rejecting bad severity and blank descriptions. |
| `tests/test_api.py` | POST success message; severity 1 and 10 accepted; rejection of empty or missing description, severity 0/11, non-integer severity (`5.5`, `"7"`, `true`), overlong description, bad patient ID, future timestamp, unknown fields and malformed JSON; several errors reported at once; invalid entries are not stored; GET sorted ascending, ties kept in insertion order, patients isolated; unexpected errors do not leak details. |
| `tests/test_trend.py` | The window is exactly 30 days ending today, same-day averaging, `null` (not 0) for empty days, logs outside the window excluded, overall average weighted by log count, empty history, and the `days` parameter validation. |

**Not automated:** the frontend. The form, table order, chart and the network-error banner were checked by hand in the browser (stopping the server mid-session to trigger the error). Browser tests with Playwright are the next step.

## Project structure

```
app/
  main.py       App factory, error handlers, serves the frontend
  routes.py     HTTP endpoints (thin: validate, call service, return)
  services.py   Business logic: create, list sorted, 30-day trend
  schemas.py    Pydantic models: all validation rules live here
  models.py     SQLAlchemy table definition
  database.py   Engine and per-request session
static/         index.html, app.js, styles.css, vendored Chart.js
tests/          pytest suite (models, API, trend)
scripts/        seed_demo.py for example data
```

## Key decisions

- **FastAPI + Pydantic for validation.** The rules are declared once on the request model, next to the fields they protect, and FastAPI applies them before my code runs. I replaced FastAPI's default error body with a simpler `{status, message, errors[{field, message}]}` shape and readable messages, because the frontend shows them to patients.
- **Layers: routes, services, schemas, models.** Routes only deal with HTTP. The logic sits in `services.py`, which takes a database session and can be tested without HTTP. The trend function also accepts `now` as a parameter so its tests are deterministic.
- **App factory with the database URL passed in.** `create_app(database_url)` builds its own engine. Each test gets a fresh in-memory database, so tests never share state and never touch the real file.
- **SQLite.** No setup for the reviewer, one file, and enough for a single-clinic prototype. Because everything goes through SQLAlchemy, moving to PostgreSQL means changing the URL.
- **Validation in three places.** The browser checks for instant feedback, the API is the real gatekeeper, and the database has `CHECK` constraints on severity and description as a last line of defence.
- **Timestamps stored in UTC.** SQLite has no timezone type, so every timestamp is converted to UTC before saving and returned with a `Z`. The browser converts to the patient's local time for display.
- **Sorting is done by the database** (`ORDER BY timestamp, id`), with an index on `(patient_id, timestamp)`. `id` breaks ties, so two entries with the same timestamp always come back in the order they were saved.
- **Table oldest first.** The requirement says the latest entries appear at the bottom, which matches the ascending API order, so the frontend shows the API result as is.
- **Trend returns every day, with `null` for days with no logs.** A day with no logs is "unknown", not "severity 0". Returning 0 would drag the line down and mislead a doctor. The chart draws no point on an empty day and connects the line across it, and the tooltip shows how many logs each average is based on.
- **The overall 30-day average is computed from all logs**, not as a mean of the daily means, so a day with five logs counts more than a day with one. There is a test for this.
- **"Last 30 days" means today plus the 29 days before it**, in UTC calendar days.
- **Errors never leak internals.** Unexpected exceptions are logged on the server and the client gets a generic message.
- **Frontend error handling.** One `api()` function turns every failure into a clear message: the server cannot be reached, the server failed (5xx), or the input was invalid (shown next to the field). The form keeps what the patient typed when a save fails, and only clears after the server confirms the save. The save button is disabled while saving, so a double click cannot create duplicates.
- **No innerHTML for user text.** Descriptions are inserted with `textContent`, so a description like `<img onerror=...>` is shown as text, not run.
- **Chart.js is vendored** in `static/vendor/` instead of loaded from a CDN, so the app works offline and no third party sees when a patient opens the page.

## Limitations and next steps

- **No authentication**, as the brief lists it as not needed. Today anyone who knows a patient ID can read and write that patient's logs. A real version needs login, with the patient ID taken from the session rather than the request, plus encryption at rest, audit logs and HIPAA-style controls.
- No editing or deleting of entries.
- No pagination on the list endpoint. Fine for one patient's logs, but it would be needed at scale.
- Day boundaries for the chart are in UTC, so for a patient in India a log at 2 AM local time counts towards the previous day. A next step is to send the patient's timezone and group by local day.
- A doctor view across several patients would be the next feature.

## AI usage

**Tools used:** Claude Code (Anthropic), an AI coding agent.

**What it touched:**
- Proposed the stack and project structure, then wrote the first version of all the code: the backend (`app/`), the frontend (`static/`), the test suite (`tests/`), the seed script, this README and `DEMO_SCRIPT.md`.
- Restyled the frontend in a second pass (summary tiles, coloured severity slider with a Mild / Moderate / Severe label, severity-coloured chart dots and table badges, phone layout). Only `static/` changed; validation, error handling and the table order stayed the same, and the 52 tests still pass.
- Ran the test suite and drove the app in a headless browser to check the form, the table order, the chart, and the error banner (by making requests fail on purpose). This found and fixed three UI bugs: the empty error banner was visible on load, the "no data" message overlapped an empty chart, and the page had no top spacing.

**What I verified or changed myself:**
<!-- Raywant: only you can write this part. Replace each TODO with what you actually did, delete the ones you did not do. Be specific; reviewers read this and may ask about it in the video. -->
- _TODO (check this is true, then remove the TODO): Typed the backend and tests myself, one step and one commit at a time, instead of pasting the files, so I understand each layer. I can explain how validation, sorting and the trend work._
- _TODO (check, then remove the TODO): Ran `pytest` on my own machine (Windows 11, Python 3.14): 52 passed._
- _TODO: Tested by hand: empty description, severity 0 and 11, `5.5`, and stopping the server to see the network error banner._
- _TODO: Checked the 30-day trend by hand against the seeded data for one or two days._
- _TODO: Anything I changed, rewrote or rejected from the AI's version, and why (for example a design decision I disagreed with)._
- _TODO: Any other AI tools I used (ChatGPT, Copilot, etc.) and for what, or "none"._
