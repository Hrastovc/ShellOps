/** ShellOps generic frontend — dashboard + manifest-driven workflow runner */

const API = "/api";

const config = window.SHELLOPS_CONFIG ?? {};
const appRoot = document.getElementById("shellops-app");
const workflowId =
  config.workflowId ?? appRoot?.dataset.workflowId ?? null;
const isDashboard = !workflowId && appRoot?.dataset.page === "dashboard";

let pollTimer = null;
let clockTimer = null;
let triggerTime = null;
let manifest = null;
let lastStatus = null;
let frozenElapsed = null;

function formatDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "—";
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }
  return `${m}:${String(s).padStart(2, "0")}`;
}

function computeETA(progressPct, elapsedSec) {
  if (progressPct <= 0 || !Number.isFinite(elapsedSec)) return null;
  if (progressPct >= 100) return 0;
  const total = elapsedSec / (progressPct * 0.01);
  return Math.max(0, total - elapsedSec);
}

function elapsedSeconds() {
  if (frozenElapsed !== null) return frozenElapsed;
  if (!triggerTime) return 0;
  return (Date.now() - triggerTime.getTime()) / 1000;
}

function parseApiError(body, fallback) {
  if (!body) return fallback;
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) {
    return body.detail.map((item) => item.msg ?? String(item)).join("; ");
  }
  return fallback;
}

async function apiRequest(method, path, body) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  const response = await fetch(`${API}${path}`, options);
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    throw new Error(parseApiError(payload, `${method} ${path} failed`));
  }
  return payload;
}

function apiWorkflowId(item) {
  return item.namespace_id ?? item.workflow_id;
}

function badgeClass(status) {
  if (status?.running) return "badge-running";
  if (status?.finished && status.success) return "badge-success";
  if (status?.finished && status.success === false) return "badge-failed";
  return "badge-idle";
}

function badgeLabel(status) {
  if (status?.running) return "Running";
  if (status?.finished && status.success) return "Complete";
  if (status?.finished && status.success === false) return "Failed";
  return "Idle";
}

function renderSteps(steps, stageCurrent, finished, success) {
  const list = document.getElementById("step-list");
  if (!list || !steps?.length) return;

  list.innerHTML = steps
    .map((name, index) => {
      const stepNumber = index + 1;
      let cls = "step";
      if (finished && success === false && stepNumber === stageCurrent) {
        cls += " step-failed";
      } else if (finished && success) {
        cls += " step-done";
      } else if (stepNumber < stageCurrent) {
        cls += " step-done";
      } else if (stepNumber === stageCurrent && stageCurrent > 0) {
        cls += " step-active";
      }
      return `<li class="${cls}"><span class="step-num">${stepNumber}</span><span>${name}</span></li>`;
    })
    .join("");
}

function renderWorkflowStatus(status) {
  lastStatus = status;

  const pct = Number(status.progress ?? 0);
  const elapsed = elapsedSeconds();
  const eta = status.finished ? null : computeETA(pct, elapsed);

  const progressBar = document.getElementById("progress-bar");
  const progressPct = document.getElementById("progress-pct");
  const elapsedEl = document.getElementById("elapsed-time");
  const etaEl = document.getElementById("eta-time");
  const messageEl = document.getElementById("status-message");
  const logTail = document.getElementById("log-tail");
  const startBtn = document.getElementById("btn-start");
  const stopBtn = document.getElementById("btn-stop");

  if (progressBar) progressBar.style.width = `${Math.min(pct, 100)}%`;
  if (progressPct) progressPct.textContent = `${pct.toFixed(1)}%`;
  if (elapsedEl) elapsedEl.textContent = formatDuration(elapsed);
  if (etaEl) {
    etaEl.textContent = eta === null ? "—" : formatDuration(eta);
  }

  if (messageEl) {
    messageEl.textContent = status.message || (status.running ? "Running…" : "Idle");
    messageEl.classList.remove("is-error", "is-success");
    if (status.finished && status.success) messageEl.classList.add("is-success");
    if (status.finished && status.success === false) messageEl.classList.add("is-error");
  }

  if (manifest?.steps) {
    renderSteps(
      manifest.steps,
      status.stage_current ?? 0,
      status.finished,
      status.success
    );
  }

  if (logTail) {
    logTail.textContent = (status.log_tail ?? []).join("\n");
    logTail.scrollTop = logTail.scrollHeight;
  }

  if (startBtn) startBtn.disabled = Boolean(status.running);
  if (stopBtn) stopBtn.disabled = !status.running;

  if (status.finished) {
    frozenElapsed = elapsed;
    stopPolling();
  }
}

function syncTriggerTime(status) {
  if (status.started_at) {
    const parsed = new Date(status.started_at);
    if (!Number.isNaN(parsed.getTime())) {
      triggerTime = parsed;
      return;
    }
  }
  if (status.running && !triggerTime) {
    triggerTime = new Date();
  }
}

function startClock() {
  stopClock();
  clockTimer = setInterval(() => {
    if (lastStatus && !lastStatus.finished) {
      renderWorkflowStatus(lastStatus);
    }
  }, 1000);
}

function stopClock() {
  if (clockTimer) {
    clearInterval(clockTimer);
    clockTimer = null;
  }
}

function startPolling(intervalMs) {
  stopPolling();
  const delay = intervalMs ?? config.pollIntervalMs ?? manifest?.poll_interval_ms ?? 2000;
  pollTimer = setInterval(pollWorkflowStatus, delay);
  pollWorkflowStatus();
  startClock();
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
  stopClock();
}

function renderParameterForm(parameters) {
  const form = document.getElementById("parameter-form");
  if (!form) return;

  if (!parameters?.length) {
    form.innerHTML = "<p class=\"muted\">No parameters — click Start to run with defaults.</p>";
    return;
  }

  form.innerHTML = parameters
    .map((param) => {
      const id = `param-${param.name}`;
      const required = param.required ? "required" : "";
      if (param.type === "boolean") {
        const checked = param.default ? "checked" : "";
        return `
          <label class="field checkbox-field" for="${id}">
            <input type="checkbox" id="${id}" name="${param.name}" ${checked} />
            ${param.label}
          </label>`;
      }
      if (param.type === "select") {
        const options = (param.options ?? []).map((value) => {
          const selected = value === String(param.default ?? "") ? "selected" : "";
          return `<option value="${value}" ${selected}>${value}</option>`;
        }).join("");
        return `
          <label class="field" for="${id}">
            <span>${param.label}</span>
            <select id="${id}" name="${param.name}" ${required}>${options}</select>
          </label>`;
      }
      const value = param.default ?? "";
      const placeholder = param.placeholder ?? "";
      const inputType = param.type === "number" ? "number" : "text";
      return `
        <label class="field" for="${id}">
          <span>${param.label}</span>
          <input type="${inputType}" id="${id}" name="${param.name}" value="${value}"
            placeholder="${placeholder}" ${required} />
        </label>`;
    })
    .join("");
}

function collectStartArgs() {
  if (typeof config.buildStartArgs === "function") {
    return config.buildStartArgs();
  }
  if (config.startArgs) {
    return config.startArgs;
  }

  const parameters = manifest?.parameters ?? [];
  if (!parameters.length) {
    return [];
  }

  const args = [];
  for (const param of parameters) {
    const element = document.getElementById(`param-${param.name}`);
    if (!element) continue;

    if (param.type === "boolean") {
      if (element.checked) {
        if (param.name === "dry_run") {
          args.push("--dry-run");
        } else {
          args.push("--" + param.name.replace(/_/g, "-"));
        }
      }
      continue;
    }

    const value = element.value?.trim?.() ?? element.value;
    if (value === "" && !param.required) {
      continue;
    }
    if (value !== "") {
      args.push(String(value));
    }
  }
  return args;
}

async function fetchManifest() {
  const data = await apiRequest("GET", "/workflows");
  manifest =
    data.workflows.find(
      (item) =>
        apiWorkflowId(item) === workflowId || item.workflow_id === workflowId
    ) ?? null;

  if (!manifest) {
    throw new Error(`Workflow not found: ${workflowId}`);
  }

  const title = document.getElementById("workflow-title");
  if (title) title.textContent = manifest.title;

  const badge = document.getElementById("namespace-badge");
  if (badge) {
    if (manifest.layer_name) {
      badge.hidden = false;
      badge.textContent = `${manifest.layer_name} · ${manifest.namespace_id}`;
    } else {
      badge.hidden = false;
      badge.textContent = `core · ${manifest.namespace_id}`;
    }
  }

  renderParameterForm(manifest.parameters);
  renderSteps(manifest.steps, 0, false, null);
  return manifest;
}

async function pollWorkflowStatus() {
  const id = apiWorkflowId(manifest);
  const status = await apiRequest(
    "GET",
    `/status?workflow_id=${encodeURIComponent(id)}`
  );
  syncTriggerTime(status);
  renderWorkflowStatus(status);
  return status;
}

async function handleStart() {
  const startBtn = document.getElementById("btn-start");
  if (startBtn) startBtn.disabled = true;

  try {
    frozenElapsed = null;
    const result = await apiRequest("POST", "/start", {
      workflow_id: apiWorkflowId(manifest),
      args: collectStartArgs(),
    });
    triggerTime = result.started_at ? new Date(result.started_at) : new Date();
    startPolling();
  } catch (error) {
    alert(error.message);
    if (startBtn) startBtn.disabled = false;
  }
}

async function handleStop() {
  try {
    await apiRequest(
      "POST",
      `/stop?workflow_id=${encodeURIComponent(apiWorkflowId(manifest))}`
    );
    frozenElapsed = elapsedSeconds();
    await pollWorkflowStatus();
  } catch (error) {
    alert(error.message);
  }
}

async function initWorkflowPage() {
  document.getElementById("btn-start")?.addEventListener("click", handleStart);
  document.getElementById("btn-stop")?.addEventListener("click", handleStop);

  await fetchManifest();

  const status = await pollWorkflowStatus();
  if (status.running) {
    startPolling();
  } else if (status.finished) {
    renderWorkflowStatus(status);
  } else {
    startPolling();
  }
}

async function fetchWorkflowStatus(id) {
  try {
    return await apiRequest("GET", `/status?workflow_id=${encodeURIComponent(id)}`);
  } catch {
    return null;
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function categoryChipClass(category) {
  const key = String(category ?? "").toLowerCase();
  if (key === "demo") return "chip-demo";
  if (key === "admin") return "chip-admin";
  if (key === "video") return "chip-video";
  return "chip-default";
}

function workflowSortRank(status) {
  if (status?.running) return 0;
  if (status?.finished && status.success === false) return 1;
  if (status?.finished && status.success) return 3;
  return 2;
}

function workflowHref(workflow) {
  return workflow.page ?? `/workflows/run.html?id=${encodeURIComponent(apiWorkflowId(workflow))}`;
}

function cardStateClass(status) {
  if (status?.running) return "is-running";
  if (status?.finished && status.success === false) return "is-failed";
  if (status?.finished && status.success) return "is-success-recent";
  return "";
}

function renderLiveStatusHtml(status) {
  if (!status) {
    return '<p class="card-live-message">Status unavailable</p>';
  }

  if (status.running) {
    const pct = Math.min(Number(status.progress ?? 0), 100);
    const step = status.stage_name
      ? `Step ${status.stage_current}/${status.stage_total}: ${status.stage_name}`
      : `Step ${status.stage_current || "?"}/${status.stage_total || "?"}`;
    const message = status.message || "Running…";
    return `
      <div class="card-live">
        <p class="card-live-step">${escapeHtml(step)}</p>
        <div class="card-progress-label">
          <span>Progress</span>
          <span data-progress-pct>${pct.toFixed(1)}%</span>
        </div>
        <div class="card-progress-track">
          <div class="card-progress-fill" data-progress-fill style="width:${pct}%"></div>
        </div>
        <p class="card-live-message" data-live-message>${escapeHtml(message)}</p>
      </div>`;
  }

  if (status.finished && status.success === false) {
    return `<p class="card-live-message" data-live-message style="color:var(--danger)">${escapeHtml(status.message || "Workflow failed")}</p>`;
  }

  if (status.finished && status.success) {
    return `<p class="card-live-message" data-live-message style="color:var(--success)">${escapeHtml(status.message || "Completed successfully")}</p>`;
  }

  return `<p class="card-live-message" data-live-message>${status.message ? escapeHtml(status.message) : "Ready to run"}</p>`;
}

function cardHintLabel(workflow, status) {
  if (status?.running && status.stage_name) {
    return `${status.stage_name} →`;
  }
  return `${workflow.steps?.length ?? 0} steps →`;
}

function renderDashboardCard(workflow, status, index = 0) {
  const href = workflowHref(workflow);
  const id = apiWorkflowId(workflow);
  const categoryClass = categoryChipClass(workflow.category);
  const layerChip = workflow.layer_name
    ? `<span class="category chip-layer" title="${escapeHtml(id)}">${escapeHtml(workflow.layer_name)}</span>`
    : "";
  const namespaceLine = workflow.layer_name
    ? `<p class="muted mono" title="Namespace">${escapeHtml(id)}</p>`
    : "";

  return `
    <a class="workflow-card workflow-card-link ${cardStateClass(status)}"
       href="${href}"
       data-workflow-id="${escapeHtml(id)}"
       style="animation-delay:${Math.min(index * 40, 320)}ms">
      <div class="card-badges">
        <span class="category ${categoryClass}">${escapeHtml(workflow.category || "workflow")}</span>
        ${layerChip}
      </div>
      <h2>${escapeHtml(workflow.title)}</h2>
      <p class="description">${escapeHtml(workflow.description || "No description provided.")}</p>
      ${namespaceLine}
      <div data-live>${renderLiveStatusHtml(status)}</div>
      <div class="card-footer">
        <span class="badge ${badgeClass(status)}" data-badge>${badgeLabel(status)}</span>
        <span class="card-open-hint" data-hint>${escapeHtml(cardHintLabel(workflow, status))}</span>
      </div>
    </a>`;
}

function renderDashboardTableRow(workflow, status) {
  const href = workflowHref(workflow);
  const id = apiWorkflowId(workflow);
  const pct = Math.min(Number(status?.progress ?? 0), 100);
  const progressCell = status?.running
    ? `<div class="table-progress">
         <div class="table-progress-bar"><div class="table-progress-fill" style="width:${pct}%"></div></div>
         <span>${pct.toFixed(0)}%</span>
       </div>`
    : `<span class="muted">—</span>`;
  const step = status?.stage_name || "—";
  const message = status?.message || "—";

  return `
    <tr class="${cardStateClass(status)}" data-workflow-id="${escapeHtml(id)}">
      <td><strong>${escapeHtml(workflow.title)}</strong><br><span class="muted mono">${escapeHtml(id)}</span></td>
      <td><span class="category ${categoryChipClass(workflow.category)}">${escapeHtml(workflow.category)}</span></td>
      <td>${workflow.layer_name ? escapeHtml(workflow.layer_name) : "core"}</td>
      <td data-col="status"><span class="badge ${badgeClass(status)}" data-badge>${badgeLabel(status)}</span></td>
      <td data-col="progress">${progressCell}</td>
      <td data-col="step">${escapeHtml(step)}</td>
      <td class="muted" data-col="message">${escapeHtml(message)}</td>
      <td><a href="${href}">Open</a></td>
    </tr>`;
}

function matchesFilter(workflow, status, filter) {
  if (filter === "all") return true;
  if (filter === "running") return Boolean(status?.running);
  if (filter === "failed") return Boolean(status?.finished && status.success === false);
  if (filter === "admin") return String(workflow.category).toLowerCase() === "admin";
  return true;
}

function groupWorkflows(entries) {
  const groups = new Map();
  for (const entry of entries) {
    const key = entry.workflow.layer_name || "core";
    const label = entry.workflow.layer_name ? `Layer: ${entry.workflow.layer_name}` : "Core workflows";
    if (!groups.has(key)) {
      groups.set(key, { key, label, entries: [] });
    }
    groups.get(key).entries.push(entry);
  }

  const sorted = [...groups.values()];
  sorted.sort((a, b) => {
    if (a.key === "core") return -1;
    if (b.key === "core") return 1;
    return a.label.localeCompare(b.label);
  });
  return sorted;
}

function updateDashboardSummary(entries) {
  const summaryEl = document.getElementById("dashboard-summary");
  if (!summaryEl) return;

  let running = 0;
  let failed = 0;
  for (const { status } of entries) {
    if (status?.running) running += 1;
    if (status?.finished && status.success === false) failed += 1;
  }
  summaryEl.textContent = `${running} running · ${failed} failed · ${entries.length} total`;
}

function updateRefreshLabel() {
  const el = document.getElementById("dashboard-refreshed");
  if (!el) return;
  const now = new Date();
  el.textContent = `Updated ${now.toLocaleTimeString()}`;
}

function renderDashboardCardsGrouped(entries, filter) {
  const filtered = entries.filter(({ workflow, status }) => matchesFilter(workflow, status, filter));
  if (!filtered.length) {
    return '<div class="empty-state">No workflows match this filter.</div>';
  }

  filtered.sort((a, b) => {
    const rank = workflowSortRank(a.status) - workflowSortRank(b.status);
    if (rank !== 0) return rank;
    return a.workflow.title.localeCompare(b.workflow.title);
  });

  let index = 0;
  return groupWorkflows(filtered)
    .map((group) => {
      const cards = group.entries
        .map((entry) => renderDashboardCard(entry.workflow, entry.status, index++))
        .join("");
      return `
        <section class="workflow-section">
          <h2 class="section-heading">${escapeHtml(group.label)}</h2>
          <div class="card-grid">${cards}</div>
        </section>`;
    })
    .join("");
}

function renderDashboardTable(entries, filter) {
  const filtered = entries.filter(({ workflow, status }) => matchesFilter(workflow, status, filter));
  if (!filtered.length) {
    return '<div class="empty-state">No workflows match this filter.</div>';
  }

  filtered.sort((a, b) => {
    const rank = workflowSortRank(a.status) - workflowSortRank(b.status);
    if (rank !== 0) return rank;
    return a.workflow.title.localeCompare(b.workflow.title);
  });

  const rows = filtered
    .map(({ workflow, status }) => renderDashboardTableRow(workflow, status))
    .join("");

  return `
    <div class="workflow-table-wrap">
      <table class="workflow-table">
        <thead>
          <tr>
            <th>Workflow</th>
            <th>Category</th>
            <th>Layer</th>
            <th>Status</th>
            <th>Progress</th>
            <th>Step</th>
            <th>Message</th>
            <th></th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}

function filteredSortedEntries(entries, filter) {
  const filtered = entries.filter(({ workflow, status }) =>
    matchesFilter(workflow, status, filter)
  );
  filtered.sort((a, b) => {
    const rank = workflowSortRank(a.status) - workflowSortRank(b.status);
    if (rank !== 0) return rank;
    return a.workflow.title.localeCompare(b.workflow.title);
  });
  return filtered;
}

function layoutKey(entries, filter) {
  return filteredSortedEntries(entries, filter)
    .map(({ workflow }) => apiWorkflowId(workflow))
    .join("\0");
}

function updateCardElement(card, workflow, status) {
  card.className = `workflow-card workflow-card-link ${cardStateClass(status)}`;

  const live = card.querySelector("[data-live]");
  if (live) {
    const prevMode = live.dataset.mode || "";
    const nextMode = status?.running
      ? "running"
      : status?.finished && status.success === false
        ? "failed"
        : status?.finished && status.success
          ? "success"
          : "idle";

    if (prevMode !== nextMode) {
      live.innerHTML = renderLiveStatusHtml(status);
      live.dataset.mode = nextMode;
      return;
    }

    if (status?.running) {
      const pct = Math.min(Number(status.progress ?? 0), 100);
      const step = status.stage_name
        ? `Step ${status.stage_current}/${status.stage_total}: ${status.stage_name}`
        : `Step ${status.stage_current || "?"}/${status.stage_total || "?"}`;
      const stepEl = live.querySelector(".card-live-step");
      const pctEl = live.querySelector("[data-progress-pct]");
      const fillEl = live.querySelector("[data-progress-fill]");
      const msgEl = live.querySelector("[data-live-message]");
      if (stepEl) stepEl.textContent = step;
      if (pctEl) pctEl.textContent = `${pct.toFixed(1)}%`;
      if (fillEl) fillEl.style.width = `${pct}%`;
      if (msgEl) msgEl.textContent = status.message || "Running…";
    } else {
      const msgEl = live.querySelector("[data-live-message]");
      const text = status?.message
        || (status?.finished && status.success === false ? "Workflow failed" : "")
        || (status?.finished && status.success ? "Completed successfully" : "")
        || "Ready to run";
      if (msgEl) msgEl.textContent = text;
    }
  }

  const badge = card.querySelector("[data-badge]");
  if (badge) {
    badge.className = `badge ${badgeClass(status)}`;
    badge.textContent = badgeLabel(status);
  }

  const hint = card.querySelector("[data-hint]");
  if (hint) hint.textContent = cardHintLabel(workflow, status);
}

function updateTableRowElement(row, workflow, status) {
  row.className = cardStateClass(status);

  const badge = row.querySelector("[data-badge]");
  if (badge) {
    badge.className = `badge ${badgeClass(status)}`;
    badge.textContent = badgeLabel(status);
  }

  const progressCell = row.querySelector('[data-col="progress"]');
  if (progressCell) {
    const pct = Math.min(Number(status?.progress ?? 0), 100);
    if (status?.running) {
      progressCell.innerHTML = `
        <div class="table-progress">
          <div class="table-progress-bar"><div class="table-progress-fill" style="width:${pct}%"></div></div>
          <span>${pct.toFixed(0)}%</span>
        </div>`;
    } else {
      progressCell.innerHTML = '<span class="muted">—</span>';
    }
  }

  const stepCell = row.querySelector('[data-col="step"]');
  if (stepCell) stepCell.textContent = status?.stage_name || "—";

  const messageCell = row.querySelector('[data-col="message"]');
  if (messageCell) messageCell.textContent = status?.message || "—";
}

function patchDashboardDom(entries) {
  const filtered = filteredSortedEntries(entries, dashboardState.filter);

  if (dashboardState.view === "table") {
    for (const { workflow, status } of filtered) {
      const row = document.querySelector(
        `tr[data-workflow-id="${CSS.escape(apiWorkflowId(workflow))}"]`
      );
      if (row) updateTableRowElement(row, workflow, status);
    }
    return;
  }

  for (const { workflow, status } of filtered) {
    const card = document.querySelector(
      `a[data-workflow-id="${CSS.escape(apiWorkflowId(workflow))}"]`
    );
    if (card) updateCardElement(card, workflow, status);
  }
}

function renderDashboardLayout(entries, filter, view) {
  const content = document.getElementById("workflow-content");
  if (!content) return;

  if (view === "table") {
    content.innerHTML = renderDashboardTable(entries, filter);
  } else {
    content.innerHTML = renderDashboardCardsGrouped(entries, filter);
    content.querySelectorAll("[data-live]").forEach((live) => {
      const card = live.closest("[data-workflow-id]");
      if (!card) return;
      const id = card.getAttribute("data-workflow-id");
      const entry = filteredSortedEntries(entries, filter).find(
        (item) => apiWorkflowId(item.workflow) === id
      );
      if (!entry?.status) return;
      const status = entry.status;
      live.dataset.mode = status.running
        ? "running"
        : status.finished && status.success === false
          ? "failed"
          : status.finished && status.success
            ? "success"
            : "idle";
    });
  }

  document.getElementById("shellops-app")?.classList.add("dashboard--settled");
}

const dashboardState = {
  workflows: [],
  entries: [],
  filter: "all",
  view: "cards",
  layoutKey: "",
};

async function refreshDashboard({ forceLayout = false } = {}) {
  const content = document.getElementById("workflow-content");
  if (!content || !dashboardState.workflows.length) return;

  const statuses = await Promise.all(
    dashboardState.workflows.map(async (workflow) => ({
      workflow,
      status: await fetchWorkflowStatus(apiWorkflowId(workflow)),
    }))
  );

  dashboardState.entries = statuses;
  updateDashboardSummary(statuses);
  updateRefreshLabel();

  const nextLayoutKey = `${dashboardState.view}:${dashboardState.filter}:${layoutKey(statuses, dashboardState.filter)}`;
  const layoutChanged = forceLayout || nextLayoutKey !== dashboardState.layoutKey;

  if (layoutChanged) {
    dashboardState.layoutKey = nextLayoutKey;
    renderDashboardLayout(statuses, dashboardState.filter, dashboardState.view);
    return;
  }

  patchDashboardDom(statuses);
}

function setDashboardFilter(filter) {
  dashboardState.filter = filter;
  document.querySelectorAll(".filter-tab").forEach((tab) => {
    tab.classList.toggle("is-active", tab.dataset.filter === filter);
  });
  refreshDashboard({ forceLayout: true });
}

function setDashboardView(view) {
  dashboardState.view = view;
  const cardsBtn = document.getElementById("view-cards");
  const tableBtn = document.getElementById("view-table");
  if (cardsBtn) {
    cardsBtn.classList.toggle("is-active", view === "cards");
    cardsBtn.setAttribute("aria-pressed", view === "cards" ? "true" : "false");
  }
  if (tableBtn) {
    tableBtn.classList.toggle("is-active", view === "table");
    tableBtn.setAttribute("aria-pressed", view === "table" ? "true" : "false");
  }
  refreshDashboard({ forceLayout: true });
}

async function initDashboard() {
  const content = document.getElementById("workflow-content");
  if (!content) return;

  document.querySelectorAll(".filter-tab").forEach((tab) => {
    tab.addEventListener("click", () => setDashboardFilter(tab.dataset.filter || "all"));
  });
  document.getElementById("view-cards")?.addEventListener("click", () => setDashboardView("cards"));
  document.getElementById("view-table")?.addEventListener("click", () => setDashboardView("table"));

  try {
    const data = await apiRequest("GET", "/workflows");
    dashboardState.workflows = data.workflows ?? [];
    if (!dashboardState.workflows.length) {
      content.innerHTML = '<div class="empty-state">No workflows are registered yet.</div>';
      updateDashboardSummary([]);
      return;
    }

    await refreshDashboard({ forceLayout: true });
    setInterval(() => refreshDashboard(), 5000);
  } catch (error) {
    content.innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
  }
}

if (isDashboard) {
  initDashboard();
} else if (workflowId) {
  initWorkflowPage().catch((error) => {
    const message = document.getElementById("status-message");
    if (message) {
      message.textContent = error.message;
      message.classList.add("is-error");
    }
  });
}
