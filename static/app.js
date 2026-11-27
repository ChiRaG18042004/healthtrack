// HealthTrack frontend. Plain JS, no build step.
"use strict";

const PATIENT_KEY = "healthtrack.patientId";
const PATIENT_ID_RE = /^[A-Za-z0-9_-]{1,64}$/;

const $ = (sel) => document.querySelector(sel);
const els = {
  patientForm: $("#patient-form"),
  patientId: $("#patient-id"),
  form: $("#symptom-form"),
  description: $("#description"),
  severity: $("#severity"),
  severityValue: $("#severity-value"),
  timestamp: $("#timestamp"),
  submitBtn: $("#submit-btn"),
  formStatus: $("#form-status"),
  banner: $("#banner"),
  bannerText: $("#banner-text"),
  logBody: $("#log-body"),
  logCount: $("#log-count"),
  tableEmpty: $("#table-empty"),
  chartCanvas: $("#trend-chart"),
  chartEmpty: $("#chart-empty"),
  chartSummary: $("#chart-summary"),
  severityWord: $("#severity-word"),
  statAvg: $("#stat-avg"),
  statTotal: $("#stat-total"),
  statLatest: $("#stat-latest"),
  statLast: $("#stat-last"),
};

let chart = null;

// ---------- API ----------

class ApiError extends Error {
  constructor(message, { status = 0, fieldErrors = [] } = {}) {
    super(message);
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

// One place that turns every failure mode into an ApiError with a message
// a patient can understand: network down, server error, or invalid input.
async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new ApiError("Could not reach the server. Check your connection and try again.");
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    // Non-JSON body, e.g. an HTML error page from a proxy.
  }

  if (!response.ok) {
    if (response.status >= 500) {
      throw new ApiError(`Server error (${response.status}). Your entry was not saved, please try again.`, {
        status: response.status,
      });
    }
    throw new ApiError(body?.message || `Request failed (${response.status}).`, {
      status: response.status,
      fieldErrors: body?.errors || [],
    });
  }
  return body;
}

const currentPatient = () => els.patientId.value.trim();
const patientPath = (id) => `/api/patients/${encodeURIComponent(id)}`;

// ---------- UI helpers ----------

function showBanner(message) {
  els.bannerText.textContent = message;
  els.banner.hidden = false;
}

function hideBanner() {
  els.banner.hidden = true;
}

function clearFieldErrors() {
  document.querySelectorAll("[data-error-for]").forEach((el) => (el.textContent = ""));
  document.querySelectorAll(".invalid").forEach((el) => el.classList.remove("invalid"));
}

function setFieldError(field, message) {
  const slot = document.querySelector(`[data-error-for="${field}"]`);
  if (slot) slot.textContent = message;
  const input = field === "patient_id" ? els.patientId : els.form.elements[field];
  if (input) input.classList.add("invalid");
}

function formatWhen(iso) {
  return new Date(iso).toLocaleString(undefined, {
    year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

function severityClass(n) {
  if (n <= 3) return "sev-low";
  if (n <= 6) return "sev-mid";
  return "sev-high";
}

function severityWord(n) {
  if (n <= 3) return "Mild";
  if (n <= 6) return "Moderate";
  return "Severe";
}

// Colours for chart points, matching the table badges.
const SEV_COLORS = { "sev-low": "#16a34a", "sev-mid": "#d97706", "sev-high": "#dc2626" };

function updateSeverityReadout() {
  const n = Number(els.severity.value);
  els.severityValue.textContent = n;
  els.severityWord.textContent = severityWord(n);
  els.severityWord.className = `severity-word ${severityClass(n)}`;
}

// ---------- Summary tiles ----------

function renderStats(logs, trend) {
  const hasTrend = trend.total_logs > 0;
  els.statAvg.textContent = hasTrend ? trend.overall_average : "–";
  els.statTotal.textContent = trend.total_logs;
  const latest = logs[logs.length - 1]; // logs arrive oldest first
  els.statLatest.textContent = latest ? latest.severity : "–";
  els.statLast.textContent = latest
    ? new Date(latest.timestamp).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })
    : "No logs yet";
}

// ---------- Table ----------

function renderTable(logs, highlightId = null) {
  els.logBody.replaceChildren();
  for (const log of logs) {
    const row = document.createElement("tr");
    if (log.id === highlightId) row.className = "new-row";

    const when = document.createElement("td");
    when.textContent = formatWhen(log.timestamp);
    when.title = log.timestamp;

    // textContent, never innerHTML: descriptions are user input.
    const desc = document.createElement("td");
    desc.className = "desc";
    desc.textContent = log.description;

    const sev = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `sev ${severityClass(log.severity)}`;
    badge.textContent = log.severity;
    sev.append(badge);

    row.append(when, desc, sev);
    els.logBody.append(row);
  }
  els.tableEmpty.hidden = logs.length > 0;
  els.logCount.textContent = logs.length ? `${logs.length} entr${logs.length === 1 ? "y" : "ies"}` : "";
}

// ---------- Chart ----------

function renderChart(trend) {
  const hasData = trend.points.some((p) => p.average_severity !== null);
  els.chartEmpty.hidden = hasData;
  // Chart.js sets an inline display style, so toggle visibility instead of `hidden`.
  els.chartCanvas.style.visibility = hasData ? "visible" : "hidden";
  els.chartSummary.textContent = hasData
    ? `Overall ${trend.overall_average} across ${trend.total_logs} log${trend.total_logs === 1 ? "" : "s"}. The line skips days with no logs.`
    : "";

  if (typeof Chart === "undefined") {
    els.chartEmpty.hidden = false;
    els.chartEmpty.textContent = "Chart library failed to load.";
    return;
  }

  const labels = trend.points.map((p) =>
    new Date(p.date + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" })
  );
  const values = trend.points.map((p) => p.average_severity);
  const counts = trend.points.map((p) => p.count);
  const pointColors = values.map((v) => (v === null ? "transparent" : SEV_COLORS[severityClass(v)]));

  if (!chart) {
    const ctx2d = els.chartCanvas.getContext("2d");
    const fillGradient = ctx2d.createLinearGradient(0, 0, 0, 300);
    fillGradient.addColorStop(0, "rgba(15, 118, 110, 0.28)");
    fillGradient.addColorStop(1, "rgba(15, 118, 110, 0.02)");
    chart = new Chart(els.chartCanvas, {
      type: "line",
      data: {
        labels,
        datasets: [{
          label: "Average severity",
          data: values,
          borderColor: "#0f766e",
          borderWidth: 3,
          backgroundColor: fillGradient, // soft teal fade under the line
          fill: true,
          cubicInterpolationMode: "monotone", // no overshoot above 10 or below 1
          spanGaps: true,
          pointRadius: 5,
          pointHoverRadius: 7,
          pointBorderWidth: 2,
          pointBorderColor: "#fff",
          pointBackgroundColor: pointColors, // each dot coloured by severity
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "nearest", intersect: false },
        scales: {
          y: {
            min: 0, max: 10,
            ticks: { stepSize: 2, color: "#5b6b7b" },
            grid: { color: "#eef2f5" },
            border: { display: false },
            title: { display: true, text: "Severity", color: "#5b6b7b" },
          },
          x: {
            ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 8, color: "#5b6b7b" },
            grid: { display: false },
          },
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: "#0f1f2e",
            padding: 10,
            cornerRadius: 8,
            displayColors: false,
            callbacks: {
              label: (ctx) => `Avg ${ctx.parsed.y} from ${counts[ctx.dataIndex]} log(s)`,
            },
          },
        },
      },
    });
  } else {
    chart.data.labels = labels;
    chart.data.datasets[0].data = values;
    chart.data.datasets[0].pointBackgroundColor = pointColors;
    chart.options.plugins.tooltip.callbacks.label = (ctx) =>
      `Avg ${ctx.parsed.y} from ${counts[ctx.dataIndex]} log(s)`;
    chart.update();
  }
}

// ---------- Data loading ----------

async function refresh(highlightId = null) {
  const patientId = currentPatient();
  if (!PATIENT_ID_RE.test(patientId)) {
    showBanner("Patient ID must be 1-64 characters: letters, digits, '-' or '_'.");
    return;
  }
  try {
    const [logs, trend] = await Promise.all([
      api(`${patientPath(patientId)}/symptoms`),
      api(`${patientPath(patientId)}/symptoms/trend?days=30`),
    ]);
    hideBanner();
    renderTable(logs, highlightId);
    renderChart(trend);
    renderStats(logs, trend);
  } catch (err) {
    showBanner(`Could not load symptom history. ${err.message}`);
  }
}

// ---------- Submit ----------

function validateForm() {
  const errors = [];
  if (!PATIENT_ID_RE.test(currentPatient())) {
    errors.push(["patient_id", "Patient ID must be 1-64 characters: letters, digits, '-' or '_'."]);
  }
  if (!els.description.value.trim()) {
    errors.push(["description", "Please describe the symptom."]);
  }
  const severity = Number(els.severity.value);
  if (!Number.isInteger(severity) || severity < 1 || severity > 10) {
    errors.push(["severity", "Severity must be between 1 and 10."]);
  }
  if (els.timestamp.value && new Date(els.timestamp.value) > new Date()) {
    errors.push(["timestamp", "Time cannot be in the future."]);
  }
  return errors;
}

async function onSubmit(event) {
  event.preventDefault();
  clearFieldErrors();
  hideBanner();
  els.formStatus.textContent = "";
  els.formStatus.className = "form-status";

  // Client-side checks give instant feedback; the server re-checks everything.
  const errors = validateForm();
  if (errors.length) {
    errors.forEach(([field, msg]) => setFieldError(field, msg));
    return;
  }

  const payload = {
    patient_id: currentPatient(),
    description: els.description.value.trim(),
    severity: Number(els.severity.value),
  };
  if (els.timestamp.value) {
    // datetime-local is in the user's local time; send it as UTC ISO 8601.
    payload.timestamp = new Date(els.timestamp.value).toISOString();
  }

  els.submitBtn.disabled = true;
  els.submitBtn.textContent = "Saving…";
  try {
    const result = await api("/api/symptoms", { method: "POST", body: JSON.stringify(payload) });
    els.formStatus.textContent = result.message;
    els.formStatus.classList.add("success");
    // Only clear the form after a confirmed save, so nothing is lost on failure.
    els.description.value = "";
    els.timestamp.value = "";
    await refresh(result.data.id);
  } catch (err) {
    err.fieldErrors.forEach((e) => setFieldError(e.field, e.message));
    showBanner(`Symptom not saved. ${err.message}`);
  } finally {
    els.submitBtn.disabled = false;
    els.submitBtn.textContent = "Save symptom";
  }
}

// ---------- Wiring ----------

function init() {
  try {
    const saved = localStorage.getItem(PATIENT_KEY);
    if (saved) els.patientId.value = saved;
  } catch { /* storage unavailable: keep the default */ }

  els.severity.addEventListener("input", updateSeverityReadout);
  updateSeverityReadout();
  els.form.addEventListener("submit", onSubmit);
  els.patientForm.addEventListener("submit", (e) => {
    e.preventDefault();
    clearFieldErrors();
    try { localStorage.setItem(PATIENT_KEY, currentPatient()); } catch { /* ignore */ }
    refresh();
  });
  $("#banner-close").addEventListener("click", hideBanner);

  refresh();
}

init();
