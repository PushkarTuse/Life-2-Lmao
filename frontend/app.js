const API_BASE = String(
  window.LIFE2_API_BASE || window.LIFELMAO_API_BASE || window.location.origin,
).replace(/\/$/, "");
const ACTIVE_RUN_CONTEXT_KEY = "lifelmao.activeRun";
const LATEST_RUN_ID_KEY = "latestRunId";
const LATEST_RUN_ROLE_KEY = "latestRunRole";
const LATEST_OUTPUT_BASENAME_KEY = "latestOutputBasename";
const VISITOR_ID_KEY = "life2_anon_visitor_id";
const SESSION_ID_KEY = "life2_session_id";
const SESSION_LAST_ACTIVITY_KEY = "life2_session_last_activity_at";
const SESSION_UNAVAILABLE_MESSAGE = "Session cookie was not available. Please sign in again.";
const POLL_INTERVAL_MS = 5000;
const SESSION_INACTIVITY_MS = 30 * 60 * 1000;
const PHASE_ORDER = [
  "queued",
  "starting",
  "building_queries",
  "listing_fetch",
  "detail_fetch",
  "dedupe",
  "scoring",
  "exporting",
];

const state = {
  activeRunId: null,
  activeRole: null,
  notifyOnComplete: true,
  apiHealthy: false,
  authConfigured: false,
  authRequired: true,
  analyticsEnabled: true,
  analyticsHeartbeatSeconds: 30,
  googleClientId: "",
  currentUser: null,
  pollTimer: null,
  heartbeatTimer: null,
  notifiedRunIds: new Set(),
  lastRun: null,
  visitorId: null,
  sessionId: null,
  sessionWasCreated: false,
  taxonomyOptions: null,
};

const elements = {
  screens: {
    idle: document.getElementById("screen-idle"),
    running: document.getElementById("screen-running"),
    complete: document.getElementById("screen-complete"),
    failed: document.getElementById("screen-failed"),
  },
  apiStatusPill: document.getElementById("api-status-pill"),
  domainSelect: document.getElementById("domain-select"),
  roleSelect: document.getElementById("role-select"),
  listingTimeLimitSelect: document.getElementById("listing-time-select"),
  locationInput: document.getElementById("location-input"),
  notifyToggle: document.getElementById("notify-toggle"),
  helperNote: document.getElementById("helper-note"),
  privacyNote: document.getElementById("privacy-note"),
  startButton: document.getElementById("btn-start"),
  startButtonText: document.querySelector("#btn-start .btn-text"),
  authCopy: document.getElementById("auth-copy"),
  authSignin: document.getElementById("auth-signin"),
  authStatusChip: document.getElementById("auth-status-chip"),
  authStatusName: document.getElementById("auth-status-name"),
  authStatusEmail: document.getElementById("auth-status-email"),
  authInlineNote: document.getElementById("auth-inline-note"),
  signOutButton: document.getElementById("btn-signout"),
  googleSigninContainer: document.getElementById("google-signin-container"),
  feedbackEmailLink: document.getElementById("feedback-email-link"),
  runStatusLabel: document.getElementById("display-status-label"),
  runId: document.getElementById("display-run-id"),
  phaseIcon: document.getElementById("phase-icon"),
  phaseText: document.getElementById("phase-text"),
  progressFill: document.getElementById("progress-fill"),
  progressPercent: document.getElementById("progress-pct"),
  statJobs: document.getElementById("stat-jobs"),
  statUrls: document.getElementById("stat-urls"),
  statRole: document.getElementById("stat-role"),
  statElapsed: document.getElementById("stat-elapsed"),
  phaseSteps: [...document.querySelectorAll(".phase-step")],
  resumeHint: document.getElementById("resume-hint"),
  completeStatusPill: document.getElementById("complete-status-pill"),
  completeBadge: document.getElementById("complete-badge"),
  completeBadgeIcon: document.getElementById("complete-badge-icon"),
  completeBadgeText: document.getElementById("complete-badge-text"),
  completeJobs: document.getElementById("complete-jobs"),
  completeTime: document.getElementById("complete-time"),
  completeRole: document.getElementById("complete-role"),
  completeStatusCopy: document.getElementById("complete-status-copy"),
  completeNote: document.getElementById("complete-note"),
  downloadButton: document.getElementById("btn-download"),
  downloadPdfButton: document.getElementById("btn-download-pdf"),
  downloadPdfButtonText: document.getElementById("btn-download-pdf-text"),
  downloadDetailedPdfButton: document.getElementById("btn-download-pdf-detailed"),
  downloadDetailedPdfButtonText: document.getElementById("btn-download-pdf-detailed-text"),
  runAgainButton: document.getElementById("btn-again"),
  failedMessage: document.getElementById("failed-msg"),
  retryButton: document.getElementById("btn-retry"),
  backButton: document.getElementById("btn-back"),
  toast: document.getElementById("toast"),
};

init();

async function init() {
  bindEvents();
  syncNotifyToggle();
  initializeFallbackTaxonomy();
  state.visitorId = getOrCreateVisitorId();
  state.sessionId = getOrCreateSessionId();

  await Promise.all([checkApiHealth(), loadAuthConfig(), loadTaxonomyOptions()]);
  await restoreAuthState();
  renderAuthState();

  await startSession();
  await trackEvent("page_view", { page: "/", metadata: { source: "boot" } });
  await trackEvent("domain_selected", {
    domain: getSelectedDomain(),
    metadata: { source: "boot", listing_time_limit_hours: getSelectedListingTimeLimitHours() },
  });
  await resumeFromLocalStorage();

  startHeartbeat();
  updateHelperNote();
}

function bindEvents() {
  elements.notifyToggle.addEventListener("click", toggleNotifications);
  elements.roleSelect.addEventListener("change", () => trackRoleSelection(elements.roleSelect.value, "change"));
  elements.domainSelect.addEventListener("change", () => handleDomainChange());
  elements.startButton.addEventListener("click", () => startRun());
  elements.downloadButton.addEventListener("click", () => downloadExcel());
  elements.downloadPdfButton.addEventListener("click", () => downloadPdf());
  elements.downloadDetailedPdfButton.addEventListener("click", () => downloadDetailedPdf());
  elements.runAgainButton.addEventListener("click", () => resetToIdle({ clearRun: true }));
  elements.retryButton.addEventListener("click", () => startRun({ reuseCurrentSelections: true }));
  elements.backButton.addEventListener("click", () => resetToIdle({ clearRun: true }));
  elements.signOutButton.addEventListener("click", () => signOut());
  elements.feedbackEmailLink.addEventListener("click", () =>
    trackEvent("feedback_email_clicked", { page: "/", metadata: { source: "hero-note" } }),
  );
  document.addEventListener("visibilitychange", handleVisibilityChange);
  window.addEventListener("pagehide", () => endSession());
}

function initializeFallbackTaxonomy() {
  const fallbackRoles = [...elements.roleSelect.options]
    .map((option) => option.value)
    .filter(Boolean);
  const fallbackTimeOptions = [...elements.listingTimeLimitSelect.options]
    .map((option) => Number(option.value))
    .filter((value) => Number.isFinite(value));

  state.taxonomyOptions = {
    default_domain: elements.domainSelect.value || "Software Engineering",
    default_listing_time_limit_hours: Number(elements.listingTimeLimitSelect.value || 24),
    time_limit_options_hours: fallbackTimeOptions,
    domains: [
      {
        name: elements.domainSelect.value || "Software Engineering",
        default_role: elements.roleSelect.value || fallbackRoles[0] || "",
        roles: fallbackRoles,
      },
    ],
  };
}

function getOrCreateVisitorId() {
  let visitorId = localStorage.getItem(VISITOR_ID_KEY);
  if (!visitorId) {
    visitorId = crypto.randomUUID();
    localStorage.setItem(VISITOR_ID_KEY, visitorId);
  }
  return visitorId;
}

function getOrCreateSessionId() {
  const now = Date.now();
  const previousActivity = Number(sessionStorage.getItem(SESSION_LAST_ACTIVITY_KEY) || "0");
  let sessionId = sessionStorage.getItem(SESSION_ID_KEY);
  const stale = !previousActivity || now - previousActivity > SESSION_INACTIVITY_MS;

  if (!sessionId || stale) {
    sessionId = crypto.randomUUID();
    sessionStorage.setItem(SESSION_ID_KEY, sessionId);
    state.sessionWasCreated = true;
  } else {
    state.sessionWasCreated = false;
  }

  sessionStorage.setItem(SESSION_LAST_ACTIVITY_KEY, String(now));
  return sessionId;
}

function touchSessionActivity() {
  sessionStorage.setItem(SESSION_LAST_ACTIVITY_KEY, String(Date.now()));
}

async function startSession() {
  touchSessionActivity();
  if (!state.sessionWasCreated) {
    return;
  }
  await trackEvent("session_start", { page: "/", metadata: { source: "boot" } });
}

function startHeartbeat() {
  stopHeartbeat();
  if (!state.analyticsEnabled) {
    return;
  }
  state.heartbeatTimer = window.setInterval(() => {
    if (document.visibilityState !== "visible") {
      return;
    }
    trackEvent("session_heartbeat", { page: window.location.pathname, metadata: { visible: true } });
  }, Math.max(15, state.analyticsHeartbeatSeconds) * 1000);
}

function stopHeartbeat() {
  if (state.heartbeatTimer) {
    window.clearInterval(state.heartbeatTimer);
    state.heartbeatTimer = null;
  }
}

function handleVisibilityChange() {
  if (document.visibilityState === "visible") {
    touchSessionActivity();
    trackEvent("session_heartbeat", { page: window.location.pathname, metadata: { resumed: true } });
  }
}

function endSession() {
  if (!state.analyticsEnabled || !navigator.sendBeacon) {
    return;
  }

  const payload = {
    visitor_id: state.visitorId,
    session_id: state.sessionId,
    event_type: "session_end",
    occurred_at: new Date().toISOString(),
    page: window.location.pathname,
    domain: getSelectedDomain(),
    role: elements.roleSelect.value,
    run_id: state.activeRunId,
    metadata: {
      visibilityState: document.visibilityState,
      listing_time_limit_hours: getSelectedListingTimeLimitHours(),
    },
  };

  const blob = new Blob([JSON.stringify(payload)], { type: "application/json" });
  navigator.sendBeacon(`${API_BASE}/analytics/events`, blob);
}

async function loadAuthConfig() {
  try {
    const response = await fetch(`${API_BASE}/auth/config`, {
      headers: { Accept: "application/json" },
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error(`Auth config failed with ${response.status}`);
    }
    const payload = await response.json();
    state.googleClientId = payload.google_client_id || "";
    state.analyticsEnabled = Boolean(payload.analytics_enabled);
    state.analyticsHeartbeatSeconds = Number(payload.analytics_heartbeat_seconds || 30);
    state.authRequired = payload.auth_required_for_curation !== false;
    state.authConfigured = Boolean(state.googleClientId);
  } catch (error) {
    console.error(error);
    state.googleClientId = "";
    state.authConfigured = false;
  }
}

async function loadTaxonomyOptions() {
  try {
    const response = await fetch(`${API_BASE}/taxonomy/options`, {
      headers: { Accept: "application/json" },
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error(`Taxonomy options failed with ${response.status}`);
    }
    const payload = await response.json();
    if (!payload?.domains?.length) {
      throw new Error("Taxonomy options were empty.");
    }
    state.taxonomyOptions = payload;
    populateTimeLimitOptions();
    populateDomainOptions();
  } catch (error) {
    console.error(error);
  }
}

async function fetchAuthState(reason = "restore") {
  let status = 0;
  try {
    const response = await fetch(`${API_BASE}/auth/me`, {
      headers: { Accept: "application/json" },
      credentials: "include",
    });
    status = response.status;
    console.debug("[auth] /auth/me", { reason, status, apiBase: API_BASE });
    if (!response.ok) {
      throw new Error(`Auth state failed with ${response.status}`);
    }
    const payload = await response.json();
    return {
      status,
      user: payload.user || null,
    };
  } catch (error) {
    console.error(error);
    return {
      status,
      user: null,
    };
  }
}

async function restoreAuthState(reason = "restore") {
  const authState = await fetchAuthState(reason);
  state.currentUser = authState.user;
  return authState;
}

async function handleUnauthorizedResponse(context, responseStatus) {
  const authState = await restoreAuthState(`${context}_401`);
  renderAuthState();
  console.warn("[auth] authenticated request returned 401", {
    context,
    runsStatus: responseStatus,
    authMeStatus: authState.status,
    apiBase: API_BASE,
  });
  if (!authState.user) {
    throw new Error(SESSION_UNAVAILABLE_MESSAGE);
  }
  throw new Error("Your session could not be verified. Please try again.");
}

function renderAuthState() {
  const signedIn = Boolean(state.currentUser);
  elements.authStatusChip.classList.toggle("hidden", !signedIn);
  elements.authSignin.classList.toggle("hidden", signedIn);

  if (signedIn) {
    elements.authStatusName.textContent = state.currentUser.display_name || "Signed in";
    elements.authStatusEmail.textContent = state.currentUser.email || "";
    elements.authCopy.textContent =
      "Signed in users can trigger curation, resume run status, and download branded Excel workbooks.";
    updateStartAvailability();
    updateHelperNote();
    return;
  }

  elements.authStatusName.textContent = "-";
  elements.authStatusEmail.textContent = "-";
  elements.authCopy.textContent =
    "Sign in to run job curation, track your usage, and download your workbook.";
  renderGoogleButton();
  updateStartAvailability();
  updateHelperNote();
}

function populateTimeLimitOptions(preferredValue = elements.listingTimeLimitSelect.value) {
  const selectedValue = String(preferredValue || state.taxonomyOptions?.default_listing_time_limit_hours || 24);
  const options = state.taxonomyOptions?.time_limit_options_hours || [24];
  elements.listingTimeLimitSelect.innerHTML = options
    .map((hours) => `<option value="${hours}">${hours} ${hours === 1 ? "hour" : "hours"}</option>`)
    .join("");
  const validValues = new Set(options.map((value) => String(value)));
  elements.listingTimeLimitSelect.value = validValues.has(selectedValue)
    ? selectedValue
    : String(state.taxonomyOptions?.default_listing_time_limit_hours || 24);
}

function populateDomainOptions(preferredDomain = getSelectedDomain()) {
  const domains = state.taxonomyOptions?.domains || [];
  if (!domains.length) {
    return;
  }

  elements.domainSelect.innerHTML = domains
    .map((domain) => `<option value="${escapeHtml(domain.name)}">${escapeHtml(domain.name)}</option>`)
    .join("");

  const domainNames = new Set(domains.map((domain) => domain.name));
  const selectedDomain = domainNames.has(preferredDomain)
    ? preferredDomain
    : state.taxonomyOptions?.default_domain || domains[0].name;
  elements.domainSelect.value = selectedDomain;
  populateRoleOptions(selectedDomain, elements.roleSelect.value);
}

function populateRoleOptions(domainName, preferredRole = elements.roleSelect.value) {
  const domainConfig = getDomainConfig(domainName);
  if (!domainConfig) {
    return;
  }

  const selectedRole = domainConfig.roles.includes(preferredRole)
    ? preferredRole
    : domainConfig.default_role || domainConfig.roles[0];

  elements.roleSelect.innerHTML = domainConfig.roles
    .map((role) => `<option value="${escapeHtml(role)}">${escapeHtml(role)}</option>`)
    .join("");
  elements.roleSelect.value = selectedRole;
}

function getDomainConfig(domainName) {
  return (state.taxonomyOptions?.domains || []).find((domain) => domain.name === domainName) || null;
}

function getSelectedDomain() {
  return elements.domainSelect.value || state.taxonomyOptions?.default_domain || "Software Engineering";
}

function getSelectedListingTimeLimitHours() {
  const value = Number(elements.listingTimeLimitSelect.value || state.taxonomyOptions?.default_listing_time_limit_hours || 24);
  return Number.isFinite(value) ? value : 24;
}

async function handleDomainChange() {
  const selectedDomain = getSelectedDomain();
  populateRoleOptions(selectedDomain);
  await trackEvent("domain_selected", {
    domain: selectedDomain,
    metadata: {
      source: "change",
      listing_time_limit_hours: getSelectedListingTimeLimitHours(),
    },
  });
  await trackRoleSelection(elements.roleSelect.value, "domain_change");
}

function renderGoogleButton() {
  if (!elements.googleSigninContainer || !elements.authInlineNote) {
    return;
  }

  if (!state.authConfigured) {
    elements.authInlineNote.textContent =
      "Google sign-in is not configured yet on this deployment. Add GOOGLE_CLIENT_ID on the backend to enable runs.";
    return;
  }

  if (!window.google?.accounts?.id) {
    elements.authInlineNote.textContent = "Google sign-in is still loading...";
    window.setTimeout(renderGoogleButton, 300);
    return;
  }

  elements.googleSigninContainer.innerHTML = "";
  elements.authInlineNote.textContent = "Use your Google account to unlock job curation.";

  window.google.accounts.id.initialize({
    client_id: state.googleClientId,
    callback: signInWithGoogle,
    auto_select: false,
    cancel_on_tap_outside: true,
    ux_mode: "popup",
  });
  window.google.accounts.id.renderButton(elements.googleSigninContainer, {
    theme: "outline",
    size: "large",
    shape: "pill",
    text: "continue_with",
    width: 280,
  });
}

async function signInWithGoogle(googleResponse) {
  if (!googleResponse?.credential) {
    showToast("Google sign-in did not return a credential.");
    return;
  }

  try {
    const response = await fetch(`${API_BASE}/auth/google`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      credentials: "include",
      body: JSON.stringify({
        credential: googleResponse.credential,
        visitor_id: state.visitorId,
        session_id: state.sessionId,
      }),
    });
    if (!response.ok) {
      const detail = await safeErrorDetail(response);
      throw new Error(detail || `Google sign-in failed with ${response.status}`);
    }
    const payload = await response.json();
    const authState = await restoreAuthState("post_google_sign_in");
    if (!authState.user) {
      state.currentUser = null;
      renderAuthState();
      console.warn("[auth] Google sign-in completed but the backend session was unavailable", {
        authMeStatus: authState.status,
        apiBase: API_BASE,
      });
      throw new Error(SESSION_UNAVAILABLE_MESSAGE);
    }
    renderAuthState();
    showToast(`Signed in as ${authState.user.email || payload.user?.email || "user"}.`);
  } catch (error) {
    console.error(error);
    showToast(error instanceof Error ? error.message : "Google sign-in failed.");
  }
}

async function signOut() {
  try {
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({}),
    });
  } catch (error) {
    console.error(error);
  }
  state.currentUser = null;
  renderAuthState();
  showToast("Signed out. Sign in again to start curation.");
}

function toggleNotifications() {
  const enabled = elements.notifyToggle.getAttribute("aria-checked") !== "true";
  elements.notifyToggle.setAttribute("aria-checked", String(enabled));
  elements.notifyToggle.dataset.on = String(enabled);
  state.notifyOnComplete = enabled;
}

function syncNotifyToggle() {
  state.notifyOnComplete = elements.notifyToggle.getAttribute("aria-checked") === "true";
}

async function checkApiHealth() {
  try {
    const response = await fetch(`${API_BASE}/health`, {
      headers: { Accept: "application/json" },
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error(`Health check failed with ${response.status}`);
    }
    const payload = await response.json();
    state.apiHealthy = payload.status === "ok";
  } catch (error) {
    console.error(error);
    state.apiHealthy = false;
  }

  elements.apiStatusPill.textContent = state.apiHealthy ? "API Online" : "API Offline";
  elements.apiStatusPill.classList.toggle("status-good", state.apiHealthy);
  elements.apiStatusPill.classList.toggle("status-bad", !state.apiHealthy);
  updateStartAvailability();
  updateHelperNote();
}

function updateStartAvailability() {
  const signedIn = Boolean(state.currentUser);
  const authReady = !state.authRequired || signedIn;
  elements.startButton.disabled = !state.apiHealthy || !authReady;
  if (!state.apiHealthy) {
    elements.startButtonText.textContent = "Start Curation";
    return;
  }
  elements.startButtonText.textContent = signedIn ? "Start Curation" : "Sign in to Start";
}

async function startRun({ reuseCurrentSelections = false } = {}) {
  if (!state.apiHealthy) {
    showToast("API is offline. Start the backend first.");
    return;
  }
  if (!state.currentUser) {
    showToast("Sign in with Google before starting a run.");
    return;
  }

  if (state.notifyOnComplete && "Notification" in window && Notification.permission === "default") {
    try {
      await Notification.requestPermission();
    } catch (error) {
      console.warn("Notification permission request failed", error);
    }
  }

  const role = elements.roleSelect.value;
  const domain = getSelectedDomain();
  const location = reuseCurrentSelections
    ? loadStoredRunContext()?.location || elements.locationInput.value.trim()
    : elements.locationInput.value.trim();
  const payload = buildRunPayload({ domain, role, location });

  await trackRoleSelection(role, "start");
  await trackEvent("domain_selected", {
    domain,
    role,
    metadata: {
      source: "start",
      listing_time_limit_hours: payload.listing_time_limit_hours,
    },
  });

  setStartLoading(true);
  try {
    const response = await fetch(`${API_BASE}/runs`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      credentials: "include",
      body: JSON.stringify(payload),
    });
    if (response.status === 401) {
      await handleUnauthorizedResponse("start_run", response.status);
    }
    if (!response.ok) {
      const detail = await safeErrorDetail(response);
      throw new Error(detail || `Run creation failed with ${response.status}`);
    }

    const run = await response.json();
    persistRunContext({
      run_id: run.run_id,
      domain,
      role,
      location,
      listing_time_limit_hours: payload.listing_time_limit_hours,
      notifyOnComplete: state.notifyOnComplete,
      output_basename: payload.output_basename,
    });
    state.activeRunId = run.run_id;
    state.activeRole = role;
    state.lastRun = run;
    showScreen("running");
    renderRunning(run);
    trackRunStatusChecked(run.run_id, "created");
    startPolling(true);
  } catch (error) {
    console.error(error);
    showToast(error instanceof Error ? error.message : "Could not start the run.");
    showFailureState({
      error_message: error instanceof Error ? error.message : "Unknown error",
    });
  } finally {
    setStartLoading(false);
  }
}

function buildRunPayload({ domain, role, location }) {
  const trimmedLocation = location.trim();
  const timestamp = new Date().toISOString().replace(/[:.]/g, "-");
  const listingTimeLimitHours = getSelectedListingTimeLimitHours();
  return {
    domain,
    roles: [role],
    locations: trimmedLocation ? [trimmedLocation] : [],
    keywords_include: [],
    source_include: ["linkedin_public"],
    // The backend normalizes unsupported or missing values back to 24 hours.
    listing_time_limit_hours: listingTimeLimitHours,
    max_jobs_per_role: 60,
    output_basename: slugify(`life2_${domain}_${role}_${listingTimeLimitHours}h_${timestamp}`),
    visitor_id: state.visitorId,
    session_id: state.sessionId,
  };
}

async function resumeFromLocalStorage() {
  const stored = loadStoredRunContext();
  if (!stored?.run_id) {
    return;
  }

  state.activeRunId = stored.run_id;
  state.activeRole = stored.role || null;
  state.notifyOnComplete = Boolean(stored.notifyOnComplete);
  if (stored.domain) {
    populateDomainOptions(stored.domain);
  }
  if (stored.listing_time_limit_hours) {
    elements.listingTimeLimitSelect.value = String(stored.listing_time_limit_hours);
  }
  elements.locationInput.value = stored.location || elements.locationInput.value;
  if (stored.role) {
    populateRoleOptions(getSelectedDomain(), stored.role);
    elements.roleSelect.value = stored.role;
  }
  elements.notifyToggle.setAttribute("aria-checked", String(state.notifyOnComplete));
  elements.notifyToggle.dataset.on = String(state.notifyOnComplete);

  if (!state.currentUser) {
    showToast("Sign in to resume your previous run.");
    return;
  }

  try {
    const run = await fetchRun(stored.run_id);
    if (run == null) {
      clearStoredRunContext();
      return;
    }
    if (run === "unauthorized") {
      return;
    }
    if (run === "forbidden") {
      clearStoredRunContext();
      showToast("Saved run access expired or belongs to another account. Start a new run.");
      return;
    }
    state.lastRun = run;
    renderRunState(run);
    trackRunStatusChecked(stored.run_id, "resume");
    if (isTerminalStatus(run.status)) {
      maybeNotify(run);
      return;
    }
    startPolling();
  } catch (error) {
    console.error(error);
    showToast("Could not resume the previous run.");
  }
}

function startPolling(runImmediate = false) {
  stopPolling();
  const pollOnce = async () => {
    if (!state.activeRunId) {
      return;
    }
    try {
      const run = await fetchRun(state.activeRunId);
      if (run == null) {
        stopPolling();
        showToast("The active run was not found anymore.");
        resetToIdle({ clearRun: true });
        return;
      }
      if (run === "unauthorized") {
        stopPolling();
        return;
      }
      if (run === "forbidden") {
        stopPolling();
        showToast("This run is no longer available for the current signed-in account.");
        resetToIdle({ clearRun: true });
        return;
      }
      state.lastRun = run;
      renderRunState(run);
      if (isTerminalStatus(run.status)) {
        stopPolling();
        maybeNotify(run);
      }
    } catch (error) {
      console.error(error);
      showToast("Status polling failed. The run may still be continuing on the server.");
    }
  };

  if (runImmediate) {
    pollOnce();
  }
  state.pollTimer = window.setInterval(pollOnce, POLL_INTERVAL_MS);
}

function stopPolling() {
  if (state.pollTimer) {
    window.clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function fetchRun(runId) {
  const response = await fetch(`${API_BASE}/runs/${encodeURIComponent(runId)}`, {
    headers: { Accept: "application/json" },
    credentials: "include",
  });
  if (response.status === 401) {
    const authState = await restoreAuthState("fetch_run_401");
    renderAuthState();
    console.warn("[auth] run status returned 401", {
      authMeStatus: authState.status,
      apiBase: API_BASE,
    });
    showToast(authState.user ? "Your session could not be verified. Please try again." : SESSION_UNAVAILABLE_MESSAGE);
    return "unauthorized";
  }
  if (response.status === 403) {
    return "forbidden";
  }
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(`Status fetch failed with ${response.status}`);
  }
  return response.json();
}

function renderRunState(run) {
  if (run.status === "failed") {
    showFailureState(run);
    return;
  }

  if (run.status === "completed" || run.status === "degraded") {
    showScreen("complete");
    renderComplete(run);
    return;
  }

  showScreen("running");
  renderRunning(run);
}

function renderRunning(run) {
  const activeRole = run.current_role || state.activeRole || "-";
  const phase = run.phase || "queued";
  const progressPercent = displayProgressPercent(run);
  elements.runStatusLabel.textContent = run.status.toUpperCase();
  elements.runId.textContent = `RUN ${run.run_id.slice(0, 8)}`;
  elements.phaseText.textContent = phaseToLabel(phase);
  elements.phaseIcon.classList.toggle("done", false);
  elements.progressFill.style.width = `${progressPercent}%`;
  elements.progressPercent.textContent = `${progressPercent}%`;
  elements.statJobs.textContent = String(run.jobs_found ?? 0);
  elements.statUrls.textContent = String(run.urls_visited ?? 0);
  elements.statRole.textContent = activeRole;
  elements.statElapsed.textContent = formatElapsed(run.started_at, run.completed_at);
  elements.resumeHint.textContent = "Safe to refresh. Progress resumes from this signed-in session.";
  updatePhaseTimeline(phase, run.status);
}

function renderComplete(run) {
  const degraded = run.status === "degraded";
  const roleLabel = state.activeRole || run.current_role || "Saved role set";
  elements.completeStatusPill.textContent = degraded ? "Degraded" : "Completed";
  elements.completeStatusPill.classList.toggle("status-good", !degraded);
  elements.completeStatusPill.classList.toggle("status-bad", degraded);
  elements.completeBadge.classList.toggle("badge-degraded", degraded);
  elements.completeBadgeIcon.textContent = degraded ? "!" : "OK";
  elements.completeBadgeText.textContent = degraded ? "Run Complete With Shortage" : "Run Complete";
  elements.completeJobs.textContent = String(run.jobs_found ?? 0);
  elements.completeTime.textContent = formatElapsed(run.started_at, run.completed_at);
  elements.completeRole.textContent = roleLabel;
  elements.completeStatusCopy.textContent = degraded
    ? "workbook ready, but job volume was below target"
    : "workbook ready for download";
  elements.completeNote.textContent = degraded && run.error_message
    ? `${run.error_message}. The workbook is still available and contains the truthful raw/final/errors sheets.`
    : "Jobs are sorted by relevance first, then salary signal. Download Excel for the full workbook, use PDF for a compact jobs_final view, or open the detailed PDF for a mobile-readable jobs_final replica.";
  elements.downloadButton.disabled = !run.export_path;
  elements.downloadPdfButton.disabled = !run.export_path;
  elements.downloadDetailedPdfButton.disabled = !run.export_path;
}

function showFailureState(run) {
  showScreen("failed");
  elements.failedMessage.textContent = run.error_message || "The run failed before an export could be created.";
}

function showScreen(screenName) {
  for (const [name, element] of Object.entries(elements.screens)) {
    element.classList.toggle("hidden", name !== screenName);
  }
}

function updatePhaseTimeline(phase, status) {
  const activeIndex = PHASE_ORDER.indexOf(phase);
  elements.phaseSteps.forEach((step, index) => {
    const stepPhase = step.dataset.phase;
    const isDone = activeIndex > index || (isTerminalStatus(status) && phase !== "failed");
    const isActive = stepPhase === phase && !isTerminalStatus(status);
    step.classList.toggle("done", isDone);
    step.classList.toggle("active", isActive);
  });
}

function phaseToLabel(phase) {
  const map = {
    queued: "Queued and waiting for the worker...",
    starting: "Warming the run pipeline...",
    building_queries: "Building LinkedIn search queries...",
    listing_fetch: "Fetching recent listing pages...",
    detail_fetch: "Opening job details and normalizing records...",
    dedupe: "Removing duplicates...",
    scoring: "Scoring by role, prestige, and salary...",
    exporting: "Writing the Excel workbook...",
    completed: "Workbook ready.",
    degraded: "Completed with shortage or scrape warnings.",
    failed: "The run failed.",
  };
  return map[phase] || "Running...";
}

function displayProgressPercent(run) {
  if (run.status === "completed") {
    return 100;
  }
  if (run.status === "degraded") {
    return 90;
  }
  if (run.status === "failed") {
    return 100;
  }
  if (run.status === "queued") {
    return 10;
  }
  const raw = clampNumber(run.progress_percent, 0, 100);
  return clampNumber(Math.round(40 + raw * 0.4), 40, 80);
}

function maybeNotify(run) {
  if (!state.notifyOnComplete) {
    return;
  }
  if (state.notifiedRunIds.has(run.run_id)) {
    return;
  }
  state.notifiedRunIds.add(run.run_id);

  const message = run.status === "degraded"
    ? `Run finished with ${run.jobs_found || 0} jobs and a volume warning.`
    : `Run finished with ${run.jobs_found || 0} jobs. Workbook ready.`;

  if ("Notification" in window && Notification.permission === "granted") {
    try {
      new Notification("Life\u00b2? workbook ready", {
        body: message,
      });
    } catch (error) {
      console.warn("Browser notification failed", error);
    }
  }

  showToast(message);
}

async function downloadExcel() {
  if (!state.activeRunId) {
    showToast("No run is active.");
    return;
  }
  if (!state.currentUser) {
    showToast("Sign in to download your workbook.");
    return;
  }

  try {
    await trackExcelDownloadIntent();
    const response = await fetch(`${API_BASE}/runs/${encodeURIComponent(state.activeRunId)}/download`, {
      credentials: "include",
    });
    if (response.status === 401) {
      await handleUnauthorizedResponse("download_excel", response.status);
    }
    if (!response.ok) {
      const detail = await safeErrorDetail(response);
      throw new Error(detail || `Download failed with ${response.status}`);
    }

    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition");
    const fileName = extractFileName(disposition) || `Life^2-${state.activeRunId}.xlsx`;
    const blobUrl = window.URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = blobUrl;
    anchor.download = fileName;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.URL.revokeObjectURL(blobUrl);
    showToast(`Download started: ${fileName}`);
  } catch (error) {
    console.error(error);
    showToast(error instanceof Error ? error.message : "Could not download the workbook.");
  }
}

async function downloadPdf() {
  if (!state.activeRunId) {
    showToast("No run is active.");
    return;
  }
  if (!state.currentUser) {
    showToast("Sign in to download your PDF.");
    return;
  }

  setPdfLoading(true);
  try {
    const downloadUrl = `${API_BASE}/runs/${encodeURIComponent(state.activeRunId)}/download/pdf?sheet=jobs_final`;
    const popup = window.open(downloadUrl, "_blank", "noopener");
    if (!popup) {
      throw new Error("PDF download was blocked by the browser. Excel is still available.");
    }
    showToast("PDF is opening in a new tab.");
  } catch (error) {
    console.error(error);
    showToast(error instanceof Error ? error.message : "PDF download failed. Excel is still available.");
  } finally {
    window.setTimeout(() => {
      setPdfLoading(false);
    }, 900);
  }
}

async function downloadDetailedPdf() {
  if (!state.activeRunId) {
    showToast("No run is active.");
    return;
  }
  if (!state.currentUser) {
    showToast("Sign in to download your detailed PDF.");
    return;
  }

  setDetailedPdfLoading(true);
  try {
    const downloadUrl = `${API_BASE}/runs/${encodeURIComponent(state.activeRunId)}/download/pdf-detailed?sheet=jobs_final`;
    const popup = window.open(downloadUrl, "_blank", "noopener");
    if (!popup) {
      throw new Error("Detailed PDF download was blocked by the browser. Excel is still available.");
    }
    showToast("Detailed PDF is opening in a new tab.");
  } catch (error) {
    console.error(error);
    showToast(error instanceof Error ? error.message : "Detailed PDF download failed. Excel is still available.");
  } finally {
    window.setTimeout(() => {
      setDetailedPdfLoading(false);
    }, 900);
  }
}

async function trackExcelDownloadIntent() {
  touchSessionActivity();
}

async function trackRoleSelection(role, source = "change") {
  await trackEvent("role_selected", {
    role,
    domain: getSelectedDomain(),
    page: "/",
    metadata: { source, listing_time_limit_hours: getSelectedListingTimeLimitHours() },
  });
}

async function trackRunStatusChecked(runId, source) {
  await trackEvent("run_status_checked", {
    run_id: runId,
    role: state.activeRole || elements.roleSelect.value,
    domain: getSelectedDomain(),
    page: "/",
    metadata: { source, listing_time_limit_hours: getSelectedListingTimeLimitHours() },
  });
}

async function trackEvent(eventType, payload = {}) {
  touchSessionActivity();
  if (!state.analyticsEnabled) {
    return;
  }

  const body = {
    visitor_id: state.visitorId,
    session_id: state.sessionId,
    event_type: eventType,
    occurred_at: new Date().toISOString(),
    page: payload.page ?? window.location.pathname,
    domain: payload.domain ?? getSelectedDomain(),
    role: payload.role ?? null,
    run_id: payload.run_id ?? state.activeRunId,
    metadata: payload.metadata || {},
  };

  try {
    await fetch(`${API_BASE}/analytics/events`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      credentials: "include",
      body: JSON.stringify(body),
    });
  } catch (error) {
    console.debug("Analytics event skipped", eventType, error);
  }
}

function extractFileName(disposition) {
  if (!disposition) {
    return null;
  }
  const encodedMatch = disposition.match(/filename\*=utf-8''([^;]+)/i);
  if (encodedMatch?.[1]) {
    return decodeURIComponent(encodedMatch[1]);
  }
  const match = disposition.match(/filename="?([^";]+)"?/i);
  return match ? match[1] : null;
}

function resetToIdle({ clearRun = false } = {}) {
  stopPolling();
  if (clearRun) {
    clearStoredRunContext();
    state.activeRunId = null;
    state.activeRole = null;
    state.lastRun = null;
  }
  showScreen("idle");
}

function persistRunContext(context) {
  localStorage.setItem(ACTIVE_RUN_CONTEXT_KEY, JSON.stringify(context));
  localStorage.setItem(LATEST_RUN_ID_KEY, context.run_id);
  localStorage.setItem(LATEST_RUN_ROLE_KEY, context.role);
  localStorage.setItem(LATEST_OUTPUT_BASENAME_KEY, context.output_basename);
}

function loadStoredRunContext() {
  const raw = localStorage.getItem(ACTIVE_RUN_CONTEXT_KEY);
  if (!raw) {
    const runId = localStorage.getItem(LATEST_RUN_ID_KEY);
    if (!runId) {
      return null;
    }
    return {
      run_id: runId,
      domain: getSelectedDomain(),
      role: localStorage.getItem(LATEST_RUN_ROLE_KEY) || "",
      location: "",
      listing_time_limit_hours: getSelectedListingTimeLimitHours(),
      notifyOnComplete: true,
      output_basename: localStorage.getItem(LATEST_OUTPUT_BASENAME_KEY) || "",
    };
  }
  try {
    return JSON.parse(raw);
  } catch (error) {
    console.warn("Could not parse stored run context", error);
    clearStoredRunContext();
    return null;
  }
}

function clearStoredRunContext() {
  localStorage.removeItem(ACTIVE_RUN_CONTEXT_KEY);
  localStorage.removeItem(LATEST_RUN_ID_KEY);
  localStorage.removeItem(LATEST_RUN_ROLE_KEY);
  localStorage.removeItem(LATEST_OUTPUT_BASENAME_KEY);
}

function setStartLoading(isLoading) {
  elements.startButton.disabled = isLoading || !state.apiHealthy || !state.currentUser;
  elements.startButtonText.textContent = isLoading
    ? "Starting..."
    : state.currentUser
      ? "Start Curation"
      : "Sign in to Start";
}

function setPdfLoading(isLoading) {
  if (!elements.downloadPdfButton || !elements.downloadPdfButtonText) {
    return;
  }
  elements.downloadPdfButton.disabled = isLoading;
  elements.downloadPdfButtonText.textContent = isLoading ? "Preparing PDF..." : "Download PDF";
}

function setDetailedPdfLoading(isLoading) {
  if (!elements.downloadDetailedPdfButton || !elements.downloadDetailedPdfButtonText) {
    return;
  }
  elements.downloadDetailedPdfButton.disabled = isLoading;
  elements.downloadDetailedPdfButtonText.textContent = isLoading
    ? "Preparing Detailed PDF..."
    : "Download Detailed PDF (Excel Replica)";
}

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.classList.add("show");
  window.clearTimeout(showToast._timerId);
  showToast._timerId = window.setTimeout(() => {
    elements.toast.classList.remove("show");
  }, 3200);
}

function formatElapsed(startedAt, completedAt = null) {
  if (!startedAt) {
    return "0s";
  }
  const start = new Date(startedAt);
  const end = completedAt ? new Date(completedAt) : new Date();
  const seconds = Math.max(0, Math.round((end - start) / 1000));
  if (seconds < 60) {
    return `${seconds}s`;
  }
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  if (minutes < 60) {
    return `${minutes}m ${remainingSeconds}s`;
  }
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  return `${hours}h ${remainingMinutes}m`;
}

function clampNumber(value, min, max) {
  const numeric = Number.isFinite(Number(value)) ? Number(value) : min;
  return Math.min(Math.max(numeric, min), max);
}

function isTerminalStatus(status) {
  return status === "completed" || status === "degraded" || status === "failed";
}

function slugify(value) {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function updateHelperNote() {
  if (!elements.helperNote) {
    return;
  }

  const host = window.location.hostname;
  const isLocalHost = host === "127.0.0.1" || host === "localhost" || host === "::1";

  if (!state.apiHealthy) {
    if (isLocalHost) {
      elements.helperNote.textContent =
        "API is offline locally. Start the backend with start-server.ps1, then refresh this page.";
    } else {
      elements.helperNote.textContent =
        "Public preview mode. The frontend is live, but the backend is currently unavailable.";
    }
    return;
  }

  if (!state.authConfigured) {
    elements.helperNote.textContent =
      "The backend is online, but Google sign-in is not configured yet. Add GOOGLE_CLIENT_ID and AUTH_COOKIE_SECRET before enabling public runs.";
    return;
  }

  if (!state.currentUser) {
    elements.helperNote.textContent =
      "Browsing stays anonymous. Sign in with Google to start curation, choose your domain and time window, resume status, and download your workbook.";
    return;
  }

  elements.helperNote.textContent =
    "Signed-in runs keep working on the server even if this tab refreshes or closes.";
}

async function safeErrorDetail(response) {
  try {
    const payload = await response.json();
    if (typeof payload?.detail === "string") {
      return payload.detail;
    }
  } catch (error) {
    console.debug("Could not parse error payload", error);
  }
  return null;
}
