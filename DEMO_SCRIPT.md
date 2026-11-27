# HealthTrack demo video script (target 8 minutes, hard limit 10)

Recorded in the AidenAI portal with screen, camera and mic. Share your **entire screen**, not one tab, so you can switch between browser, editor and terminal. Webcam on the whole time.

Lines in quotes are what to say. Say them in your own words, don't read them. Items marked **[CHECK]** are guesses to confirm before recording.

**Timing plan:** requirements demo 0:00 to 5:30, code walkthrough 5:30 to 7:30, wrap-up 7:30 to 8:00. That leaves 2 minutes of slack.

## Before you record

```bash
rm -f healthtrack.db                      # start clean
python -m scripts.seed_demo patient-001   # adds 10 example logs over the last 4 weeks
uvicorn app.main:app --reload
```

- Browser tab 1: http://127.0.0.1:8000 (the app). Tab 2: http://127.0.0.1:8000/docs (Swagger).
- Editor tabs, in this order: `app/schemas.py`, `app/routes.py`, `app/services.py`, `app/main.py`, `app/models.py`, `static/app.js`.
- A second terminal open in the project folder, for `pytest`.
- Zoom browser and editor to about 125% so text is readable in the recording.
- In Swagger, pre-open `POST /api/symptoms` and click "Try it out", so you only paste bodies on camera.
- Do one full dry run, then re-run the three setup commands so the data is clean again.

---

## 0:00 Intro (30 s)

"Hi, I'm **[CHECK: your name. The invite is addressed to Chirag, this project says Raywant. Use the name on your application.]**. This is HealthTrack, where a patient logs symptoms and their doctor can see how they've been doing between visits. The backend is FastAPI with SQLite, the frontend is plain JavaScript with Chart.js, served by the same app, so it runs with one command. I'll go through each requirement in order, then walk through the code."

## 0:30 Must 1: data model, 5+ logs with unique timestamps (45 s)

- On the app tab, point at the table: "This patient has ten logs from the seed script, each with its own timestamp, description and severity."
- Switch to `app/models.py`: "One table: id, patient_id, description, severity, timestamp. Two CHECK constraints mean the database itself refuses a severity outside 1 to 10 or a blank description, even if a row skipped the API. There's an index on patient_id plus timestamp, because every read is 'this patient's logs in time order'."
- "There's also a test that stores and reads back five logs with unique timestamps for one patient, which is the check in the brief."

## 1:15 Must 2: POST with validation (1 min 30 s)

In the app:
- Clear the description, click **Save symptom**: "The browser catches an empty description straight away: 'Please describe the symptom.'"
- Type "Sore throat", drag severity to 7 (the label turns from Moderate to Severe as you drag), Save: "Green success message, the new row appears at the bottom of the table, highlighted, and the tiles at the top update."

Switch to Swagger, `POST /api/symptoms`. Paste each body and Execute:

| Body | Expected (verified) |
|---|---|
| `{"patient_id": "patient-001", "description": "   ", "severity": 5}` | 422, "Description must not be empty." |
| `{"patient_id": "patient-001", "description": "Cough", "severity": 11}` | 422, "Severity must be between 1 and 10." |
| `{"patient_id": "patient-001", "description": "Cough", "severity": "7"}` | 422, "Severity must be a whole number between 1 and 10." |
| `{"patient_id": "patient-001", "description": "Cough", "severity": 4}` | 201, "Symptom logged successfully." |

"I'm testing the API directly because the browser checks are only a convenience. Anyone can send a request without the page, so the server is what actually enforces the rules. The string '7' is rejected rather than quietly converted, and spaces-only counts as empty. Every error has the same shape, a status, a message and a list of field errors, so the frontend handles them all in one place."

## 2:45 Must 3: GET sorted ascending (40 s)

Swagger, `GET /api/patients/{patient_id}/symptoms`, patient `patient-001`, Execute. Scroll the response.

"Oldest first. The database sorts with ORDER BY timestamp, then id. The id is a tie-breaker: if two entries share a timestamp they always come back in the order they were saved, so the result is deterministic. An unknown patient gets an empty list, not a 404, because patients aren't a separate resource here."

## 3:25 Should 1: form and table, latest at the bottom (20 s)

Back on the app tab. "The table shows the API result as it comes, so the newest entry, the Cough I just added, is the last row. Times are stored in UTC and shown in my local time."

## 3:45 Should 2: frontend error handling (1 min)

- In the uvicorn terminal, press **Ctrl+C**.
- In the app, type "Cough", click Save: "Red banner: 'Symptom not saved. Could not reach the server.' The text I typed is still there, so the patient doesn't lose it. The form only clears after the server confirms the save."
- Restart with `uvicorn app.main:app --reload`, click Save again: "Now it saves."
- "Server errors get their own message, and the Save button is disabled while saving, so a double click can't create a duplicate."

## 4:45 Could: 30-day trend chart (45 s)

Scroll to the chart.

"Average severity per day for the last 30 days. Each dot is coloured by severity, and hovering a point shows how many logs that average comes from. The 30-day average tile at the top is the same number as the overall line above the chart. Two decisions matter for a doctor here. Days with no logs are null, not zero, because a zero would look like the patient felt great when really we just don't know. And the overall number above the chart is the average of every log, not the average of daily averages, so a day with five logs counts more than a day with one."

## 5:30 Code walkthrough (2 min)

For each file, say what it does and **why** it's built that way. The "why" is where the technical explanation marks are.

1. **Structure (15 s)**, show the file tree: "Four layers. Routes only handle HTTP, services hold the logic, schemas hold every validation rule, models define the table. Each part can be read and tested on its own."

2. **`app/schemas.py`, `SymptomCreate` (30 s)**: "All input rules are declared here, next to the fields. Whitespace stripping plus my `description_not_blank` validator is why spaces-only is rejected. `strict=True` on severity is why '7' and 5.5 are refused. `extra='forbid'` turns a typo like 'severty' into an error instead of silently ignoring it. A timestamp more than five minutes in the future is rejected."

3. **`app/routes.py`, `create_symptom` (15 s)**: "The route is three lines. FastAPI has already validated the body, so it just calls the service and wraps the result in the success message."

4. **`app/main.py`, `validation_exception_handler` and `create_app` (25 s)**: "FastAPI's default validation errors are technical, so I convert them into one simple shape with readable messages the frontend can show to a patient. Unexpected errors are logged on the server and the client gets a generic message, so no stack traces leak. `create_app` takes the database URL, which is how every test gets its own fresh in-memory database."

5. **`app/services.py`, `severity_trend` (20 s)**: "It makes a bucket for every day in the window, so the x-axis is continuous and gaps show as gaps. It takes `now` as a parameter so the tests can pin the date and never go flaky."

6. **`static/app.js`, `api()` (15 s)**: "One function turns every failure, network down, server error or invalid input, into a message the patient understands. User text always goes in with textContent, never innerHTML, so a description can't inject script."

7. **Tests (10 s)**, in the second terminal run `pytest -q`: "52 tests covering the model, every validation case, sorting and the trend maths, each on a fresh in-memory database."

## 7:30 Wrap-up (30 s)

"Next steps: login, so the patient ID comes from the session instead of the request, because right now anyone with an ID could read those logs. Group the chart by the patient's local day rather than UTC. And a doctor view across patients. I used Claude Code to write the first version of the code, tests and docs. **[CHECK: say what you actually verified or changed, matching the README's AI usage section. For example: 'I read every file, ran the tests on my machine, tested the error cases by hand, and changed X.']** Thanks for watching."

---

## If something goes wrong on camera

- Swagger says the body is invalid JSON: a smart quote slipped in. Retype the quotes.
- Port 8000 busy after restarting: wait two seconds and run uvicorn again.
- Running long: cut the test mention in Must 1 and walkthrough step 3 (routes) first. Keep the "why" sentences.
