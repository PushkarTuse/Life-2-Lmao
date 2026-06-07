const API_BASE = String(
  window.LIFE2_API_BASE || window.LIFELMAO_API_BASE || window.location.origin,
).replace(/\/$/, "");
const ADMIN_TOKEN_KEY = "life2.admin.token";

const elements = {
  tokenForm: document.getElementById("admin-token-form"),
  tokenInput: document.getElementById("admin-token-input"),
  statusCopy: document.getElementById("admin-status-copy"),
  summaryUsers: document.getElementById("summary-users"),
  summaryVisitors: document.getElementById("summary-visitors"),
  summarySessions: document.getElementById("summary-sessions"),
  summaryAverageSession: document.getElementById("summary-average-session"),
  summaryStarted: document.getElementById("summary-started"),
  summaryTerminal: document.getElementById("summary-terminal"),
  summaryDownloads: document.getElementById("summary-downloads"),
  summaryReturning: document.getElementById("summary-returning"),
  topSelectedRoles: document.getElementById("top-selected-roles"),
  topTriggeredRoles: document.getElementById("top-triggered-roles"),
  countrySplit: document.getElementById("country-split"),
  domainSplit: document.getElementById("domain-split"),
  visitorsTableBody: document.getElementById("visitors-table-body"),
  eventsTableBody: document.getElementById("events-table-body"),
};

init();

function init() {
  elements.tokenForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const token = elements.tokenInput.value.trim();
    if (!token) {
      elements.statusCopy.textContent = "Enter ADMIN_TOKEN to load analytics.";
      return;
    }
    sessionStorage.setItem(ADMIN_TOKEN_KEY, token);
    loadAnalytics();
  });

  const saved = sessionStorage.getItem(ADMIN_TOKEN_KEY);
  if (saved) {
    elements.tokenInput.value = saved;
    loadAnalytics();
  }
}

async function loadAnalytics() {
  const token = sessionStorage.getItem(ADMIN_TOKEN_KEY);
  if (!token) {
    elements.statusCopy.textContent = "Enter ADMIN_TOKEN to load analytics.";
    return;
  }

  elements.statusCopy.textContent = "Loading analytics...";
  try {
    const [summary, visitors, events] = await Promise.all([
      fetchJson("/admin/analytics/summary", token),
      fetchJson("/admin/analytics/visitors?limit=200", token),
      fetchJson("/admin/analytics/events?limit=100", token),
    ]);
    renderSummary(summary);
    renderVisitors(visitors.rows || []);
    renderEvents(events.rows || []);
    elements.statusCopy.textContent = "Analytics loaded.";
  } catch (error) {
    console.error(error);
    elements.statusCopy.textContent =
      error instanceof Error ? error.message : "Could not load analytics.";
  }
}

async function fetchJson(path, token) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
    },
    credentials: "include",
  });
  if (!response.ok) {
    let detail = "";
    try {
      const payload = await response.json();
      detail = payload.detail || "";
    } catch (error) {
      console.debug("Could not parse admin error", error);
    }
    throw new Error(detail || `Admin request failed with ${response.status}`);
  }
  return response.json();
}

function renderSummary(summary) {
  elements.summaryUsers.textContent = String(summary.signed_in_users ?? 0);
  elements.summaryVisitors.textContent = String(summary.total_visitors ?? 0);
  elements.summarySessions.textContent = String(summary.total_sessions ?? 0);
  elements.summaryAverageSession.textContent = formatDuration(summary.average_session_seconds || 0);
  elements.summaryStarted.textContent = String(summary.curation_started ?? 0);
  elements.summaryTerminal.textContent =
    `${summary.completed_runs ?? 0} / ${summary.degraded_runs ?? 0} / ${summary.failed_runs ?? 0}`;
  elements.summaryDownloads.textContent = String(summary.excel_downloads ?? 0);
  elements.summaryReturning.textContent =
    `${summary.returning_visitors ?? 0} returning / ${summary.new_visitors ?? 0} new`;
  renderMetricList(elements.topSelectedRoles, summary.top_roles_selected || [], "role");
  renderMetricList(elements.topTriggeredRoles, summary.top_roles_triggered || [], "role");
  renderMetricList(elements.countrySplit, summary.country_split || [], "country");
  renderMetricList(elements.domainSplit, summary.domain_split || [], "domain");
}

function renderMetricList(target, rows, keyName) {
  if (!rows.length) {
    target.innerHTML = '<p class="admin-empty">No data yet.</p>';
    return;
  }

  target.innerHTML = rows
    .map((row) => {
      const label = escapeHtml(String(row[keyName] || "Unknown"));
      const count = escapeHtml(String(row.count || 0));
      return `
        <div class="admin-list-row">
          <span>${label}</span>
          <strong>${count}</strong>
        </div>
      `;
    })
    .join("");
}

function renderVisitors(rows) {
  if (!rows.length) {
    elements.visitorsTableBody.innerHTML =
      '<tr><td colspan="9" class="admin-empty-cell">No visitors recorded yet.</td></tr>';
    return;
  }

  elements.visitorsTableBody.innerHTML = rows
    .map((row) => `
      <tr>
        <td>${escapeHtml(row.email || "Anonymous")}</td>
        <td>${escapeHtml(row.display_name || "-")}</td>
        <td>${escapeHtml(formatDate(row.first_seen_at))}</td>
        <td>${escapeHtml(formatDate(row.last_seen_at))}</td>
        <td>${escapeHtml(String(row.visit_count || 0))}</td>
        <td>${escapeHtml(String(row.runs_triggered || 0))}</td>
        <td>${escapeHtml(String(row.downloads || 0))}</td>
        <td>${escapeHtml(row.latest_role || "-")}</td>
        <td>${escapeHtml(row.approximate_country || "-")}</td>
      </tr>
    `)
    .join("");
}

function renderEvents(rows) {
  if (!rows.length) {
    elements.eventsTableBody.innerHTML =
      '<tr><td colspan="7" class="admin-empty-cell">No analytics events recorded yet.</td></tr>';
    return;
  }

  elements.eventsTableBody.innerHTML = rows
    .map((row) => `
      <tr>
        <td>${escapeHtml(formatDate(row.created_at))}</td>
        <td>${escapeHtml(row.event_type || "-")}</td>
        <td>${escapeHtml(row.email || row.user_id || "Anonymous")}</td>
        <td>${escapeHtml(row.domain || "-")}</td>
        <td>${escapeHtml(row.role || "-")}</td>
        <td>${escapeHtml(row.run_id || "-")}</td>
        <td><code>${escapeHtml(JSON.stringify(row.metadata || {}))}</code></td>
      </tr>
    `)
    .join("");
}

function formatDate(value) {
  if (!value) {
    return "-";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString();
}

function formatDuration(seconds) {
  const totalSeconds = Math.max(0, Math.round(Number(seconds) || 0));
  if (totalSeconds < 60) {
    return `${totalSeconds}s`;
  }
  const minutes = Math.floor(totalSeconds / 60);
  const remainingSeconds = totalSeconds % 60;
  if (minutes < 60) {
    return `${minutes}m ${remainingSeconds}s`;
  }
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  return `${hours}h ${remainingMinutes}m`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
