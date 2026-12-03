/* Case Precedent Finder — wizard console.
 * One step per screen: 1 Enter issue → 2 Check understanding → 3 Review matches
 * → 4 Follow steps → 5 Approve reply. Uses the FastAPI backend when it is
 * running, and falls back to the in-browser engine (local_engine.js) when not.
 */
const API_BASE = window.location.protocol === "file:" ? "http://127.0.0.1:8000" : "";
const LOCAL_AUDIT_KEY = "cpf_tsr_audit_log_v1";
const LOCAL_CHECKS_KEY = "cpf_step_checks_v1";
const BRAND = window.BRAND || {};
const AGENT_NAME = BRAND.agentName || "Support Agent";

const STEPS = {
  1: { title: "Enter the customer's issue", sub: "Paste what the customer wrote, in their own words, or pick a sample ticket.", next: "Analyze ticket →" },
  2: { title: "What the AI understood", sub: "A short summary, any warnings, and the key details it found. Check they are right before moving on.", next: "See matches →" },
  3: { title: "Similar cases we found", sub: "Best match first. Each card says why it matched and how sure we are. Orange cards are for an older version, so be careful.", next: "See next steps →" },
  4: { title: "What to do now", sub: "Do these in order and tick each one when it is done. Lines marked DO NOT are old fixes that would be unsafe here.", next: "Write the reply →" },
  5: { title: "Approve the reply", sub: "Read the draft, change it if needed, then approve. Nothing is ever sent to the customer automatically.", next: "" },
};

const CATEGORY = {
  "Active Current Case": { label: "Happening now", tag: "tag-live" },
  "Known Bug": { label: "Known bug", tag: "tag-bug" },
  "Recommended Playbook": { label: "Fix guide", tag: "tag-guide" },
  "Past Resolved Case": { label: "Solved before", tag: "tag-past" },
};

const state = {
  step: 1,
  stepsDone: 0,
  view: "wizard",
  backendOnline: false,
  presets: [],
  presetFilter: "ALL",
  activePresetKey: null,
  currentBriefing: null,
  analyzing: false,
  replyApproved: false,
  selectedCategory: "ALL",
  hideOutdated: false,
  feedbackGiven: {},
  knowledgeData: null,
  kbFilterRepo: "all",
  kbSearchQuery: "",
  completedSteps: JSON.parse(localStorage.getItem(LOCAL_CHECKS_KEY) || "{}"),
  localAuditLog: JSON.parse(localStorage.getItem(LOCAL_AUDIT_KEY) || "[]"),
};

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showToast(message) {
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = message;
  $("toastContainer").appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

async function copyText(text, label = "Copied to clipboard") {
  try {
    await navigator.clipboard.writeText(text);
    showToast(label);
  } catch {
    showToast("Copy is not available in this browser");
  }
}

async function fetchJsonWithFallback(path, options = {}, localFn) {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3500);
    const res = await fetch(`${API_BASE}${path}`, { ...options, signal: controller.signal });
    clearTimeout(timer);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    state.backendOnline = true;
    return await res.json();
  } catch {
    state.backendOnline = false;
    return localFn();
  }
}

function updateConnectionPill(totalRecords) {
  const pill = $("repoHealthPill");
  pill.classList.toggle("offline", !state.backendOnline);
  pill.innerHTML = `<span class="dot"></span><span>${totalRecords} records · ${state.backendOnline ? "Live API" : "Offline mode"}</span>`;
}

// ===================================================================
// Views (wizard / how it works / tests / knowledge base)
// ===================================================================

function showView(name) {
  state.view = name;
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
  document.querySelectorAll(".side-link[data-view]").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  renderWizardNav();
  window.scrollTo({ top: 0 });
}

// ===================================================================
// Wizard navigation
// ===================================================================

function goStep(n) {
  if (n > 1 && !state.currentBriefing) {
    showToast("Analyze a ticket in Step 1 first.");
    n = 1;
  }
  state.step = n;
  if (state.view !== "wizard") showView("wizard");

  document.querySelectorAll(".step-panel").forEach((p) => p.classList.toggle("active", Number(p.dataset.panel) === n));
  const cfg = STEPS[n];
  $("wizKicker").textContent = `Step ${n} of 5`;
  $("wizTitle").textContent = cfg.title;
  $("wizSub").textContent = cfg.sub;
  $("progressFill").style.width = `${n * 20}%`;
  $("backBtn").disabled = n === 1;
  $("nextBtn").classList.toggle("is-hidden", n === 5); // keep its space so the footer stays balanced
  if (!state.analyzing) $("nextBtn").innerHTML = cfg.next;

  if (n === 5) renderDoneCard();
  renderFootInfo();
  renderWizardNav();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function markStepDone(n) {
  if (n > state.stepsDone) state.stepsDone = n;
  renderWizardNav();
}

function renderWizardNav() {
  document.querySelectorAll(".wnav").forEach((btn) => {
    const n = Number(btn.dataset.step);
    const inWizard = state.view === "wizard";
    btn.disabled = n > 1 && !state.currentBriefing;
    btn.classList.toggle("current", inWizard && n === state.step);
    btn.classList.toggle("done", n <= state.stepsDone && !(inWizard && n === state.step));
    btn.setAttribute("aria-current", inWizard && n === state.step ? "step" : "false");
  });
}

function renderFootInfo() {
  const b = state.currentBriefing;
  const info = $("footInfo");
  if (!b) {
    info.textContent = "Nothing analyzed yet";
    return;
  }
  const m = b.matches || [];
  const texts = {
    1: `Last analyzed: ${b.ticket_id}`,
    2: `${b.metrics.records_scanned} records searched in ${b.metrics.latency_ms} ms`,
    3: `${m.length} matches · ${m.filter((x) => x.category === "Active Current Case").length} happening now`,
    4: $("checklistProgress").textContent,
    5: state.replyApproved ? "Reply approved" : "Reply waiting for your approval",
  };
  info.textContent = texts[state.step] || "";
}

async function onNext() {
  if (state.step === 1) {
    const ok = await runTriage();
    if (ok) {
      markStepDone(1);
      goStep(2);
    }
    return;
  }
  markStepDone(state.step);
  goStep(Math.min(5, state.step + 1));
}

function onBack() {
  goStep(Math.max(1, state.step - 1));
}

// ===================================================================
// Step 1 — presets and intake
// ===================================================================

function fillFromPreset(presetKey) {
  const p = state.presets.find((x) => x.key === presetKey);
  if (!p) return false;
  state.activePresetKey = p.key;
  $("ticketIdInput").value = p.ticket_id;
  $("severitySelect").value = p.severity;
  $("problemInput").value = p.problem_statement;
  ["overrideComponent", "overrideVersion", "overrideResource", "overrideEnv"].forEach((id) => ($(id).value = ""));
  renderPresets();
  return true;
}

function renderPresetFilter() {
  const badges = ["ALL", ...new Set(state.presets.map((p) => p.badge))];
  $("presetFilter").innerHTML = badges
    .map((b) => `<button class="pill ${state.presetFilter === b ? "active" : ""}" data-badge="${escapeHtml(b)}">${b === "ALL" ? "All" : escapeHtml(b.toLowerCase())}</button>`)
    .join("");
  $("presetFilter").querySelectorAll(".pill").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.presetFilter = btn.dataset.badge;
      renderPresetFilter();
      renderPresets();
    })
  );
}

function renderPresets() {
  const list = state.presets.filter((p) => state.presetFilter === "ALL" || p.badge === state.presetFilter);
  $("presetList").innerHTML = list
    .map(
      (p) => `
      <button class="preset ${state.activePresetKey === p.key ? "active" : ""}" data-preset="${escapeHtml(p.key)}">
        <span class="preset-badge">${escapeHtml(p.badge)}</span>
        <span class="preset-name">${escapeHtml(p.name)}</span>
      </button>`
    )
    .join("");
  $("presetList").querySelectorAll(".preset").forEach((btn) =>
    btn.addEventListener("click", () => {
      fillFromPreset(btn.dataset.preset);
      showToast("Sample loaded. Press Analyze ticket.");
    })
  );
}

async function runTriage() {
  const problem = $("problemInput").value.trim();
  if (problem.length < 5) {
    showToast("Please type the customer's problem first (at least 5 characters).");
    $("problemInput").focus();
    return false;
  }

  state.analyzing = true;
  const next = $("nextBtn");
  next.disabled = true;
  next.innerHTML = `<span class="spinner"></span><span>Searching 4 sources...</span>`;

  const payload = {
    ticket_id: $("ticketIdInput").value.trim() || "CASE-NEW",
    severity: $("severitySelect").value,
    problem_statement: problem,
    override_component: $("overrideComponent").value.trim() || null,
    override_version: $("overrideVersion").value.trim() || null,
    override_resource_state: $("overrideResource").value.trim() || null,
    override_environment: $("overrideEnv").value.trim() || null,
  };

  try {
    const b = await fetchJsonWithFallback(
      "/api/triage",
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) },
      () => window.LocalTriageEngine.runTriage(payload)
    );
    state.currentBriefing = b;
    state.stepsDone = 0;
    state.replyApproved = false;
    state.feedbackGiven = {};
    state.selectedCategory = "ALL";
    document.querySelectorAll("#categoryFilterBar .pill").forEach((p) => p.classList.toggle("active", p.dataset.cat === "ALL"));
    updateConnectionPill(b.metrics.records_scanned);
    renderBriefing(b);
    return true;
  } catch (err) {
    showToast(`Something went wrong: ${err.message}`);
    return false;
  } finally {
    state.analyzing = false;
    next.disabled = false;
    next.innerHTML = STEPS[state.step].next || "";
  }
}

// ===================================================================
// Step 2 — understanding
// ===================================================================

function renderBriefing(b) {
  $("ticketChip").classList.remove("hidden");
  $("telTicket").textContent = b.ticket_id;
  $("telMeta").textContent = `${b.severity} · ${b.metrics.latency_ms} ms`;
  $("telEngine").textContent = b.metrics.engine_mode;
  $("telEngine").title = b.metrics.engine_mode;
  $("execSummaryBox").textContent = b.executive_triage_summary;

  const alerts = [];
  if (b.has_active_peer_incident) {
    alerts.push(alertHtml("live", "!", "Other customers have this problem right now.", "A colleague may already be working on it. Link this ticket to theirs instead of starting from zero."));
  }
  if (b.has_version_drift_warning) {
    alerts.push(alertHtml("warn", "⚠", "Careful: some results are for an older version.", "A fix that worked there may not work, or may cause harm, on this customer's version. Read the orange notes first."));
  }
  if (b.is_novel_or_low_confidence) {
    alerts.push(alertHtml("info", "?", "This looks like a new problem.", "No confirmed fix exists for this exact version, so we will not guess one. Collect the details in guide PB-001, then escalate."));
  }
  $("alertBanners").innerHTML = alerts.join("");

  const s = b.signals;
  const chips = (arr, cls = "") => (arr && arr.length ? `<div class="chips">${arr.map((x) => `<span class="chip ${cls}">${escapeHtml(x)}</span>`).join("")}</div>` : `<span class="muted-sm">None found</span>`);
  $("signalsGrid").innerHTML = `
    <div class="signal"><div class="signal-label">Product part</div><div class="signal-value">${escapeHtml(s.component)}</div></div>
    <div class="signal"><div class="signal-label">Version</div><div class="signal-value">${escapeHtml(s.version)}</div></div>
    <div class="signal"><div class="signal-label">System load</div><div class="signal-value">${escapeHtml(s.resource_state)}</div></div>
    <div class="signal"><div class="signal-label">What goes wrong</div>${chips(s.symptoms)}</div>
    <div class="signal"><div class="signal-label">Error codes</div>${chips(s.error_signatures, "chip-err")}</div>
    <div class="signal"><div class="signal-label">What changed &amp; where</div><div class="signal-value">${escapeHtml(s.recent_changes)}<small>${escapeHtml(s.environment_context)}</small></div></div>
  `;
  $("signalSpansBox").innerHTML = (s.signal_spans || [])
    .map(
      (sp) => `<div class="span-item"><strong>${escapeHtml(sp.label)}:</strong> ${escapeHtml(sp.value)} (${sp.confidence}%)<span class="span-quote">"${escapeHtml(sp.source_quote)}"</span></div>`
    )
    .join("");

  const m = b.matches || [];
  $("countAll").textContent = m.length;
  $("countActive").textContent = m.filter((x) => x.category === "Active Current Case").length;
  $("countBugs").textContent = m.filter((x) => x.category === "Known Bug").length;
  $("countPlaybooks").textContent = m.filter((x) => x.category === "Recommended Playbook").length;
  $("countPast").textContent = m.filter((x) => x.category === "Past Resolved Case").length;

  renderMatchCards();
  renderPlan(b);
  $("draftReplyBox").value = b.draft_customer_response;
  renderWizardNav();
}

function alertHtml(kind, icon, title, body) {
  return `<div class="alert alert-${kind}"><span class="alert-icon">${icon}</span><div><strong>${escapeHtml(title)}</strong><span class="alert-body">${escapeHtml(body)}</span></div></div>`;
}

// ===================================================================
// Step 3 — match cards
// ===================================================================

function renderMatchCards() {
  const b = state.currentBriefing;
  if (!b) return;
  let items = [...b.matches];
  if (state.selectedCategory !== "ALL") items = items.filter((m) => m.category === state.selectedCategory);
  if (state.hideOutdated) {
    items = items.filter((m) => m.version_compatibility !== "Version Mismatch / Outdated" && !String(m.verification_badge).includes("Unverified"));
  }

  const box = $("matchCardsContainer");
  if (!items.length) {
    box.innerHTML = `<div class="empty">Nothing to show with this filter. Try "All".</div>`;
    return;
  }

  box.innerHTML = items
    .map((m) => {
      const cat = CATEGORY[m.category] || { label: m.category, tag: "" };
      const isOld = m.version_compatibility === "Version Mismatch / Outdated";
      const isLive = m.category === "Active Current Case";
      const ringCls = m.confidence_score >= 75 ? "" : m.confidence_score >= 55 ? "med" : "low";
      const verTag = isOld ? "tag-warn" : m.version_compatibility === "Exact Match" ? "tag-ok" : "";
      const bd = m.confidence_breakdown || {};
      const bar = (label, v) => `<div><div class="bar-label"><span>${label}</span><strong>${v}%</strong></div><div class="bar"><div style="width:${v}%"></div></div></div>`;
      const given = state.feedbackGiven[m.record_id] || {};
      const steps = m.extracted_steps || [];
      return `
        <article class="match ${isOld ? "is-old" : ""} ${isLive ? "is-live" : ""}">
          <div class="match-top">
            <div>
              <div class="match-tags">
                <span class="tag ${cat.tag}">${escapeHtml(cat.label)}</span>
                <span class="tag tag-mono">${escapeHtml(m.record_id)}</span>
                <span class="tag ${verTag}">${escapeHtml(isOld ? "Older version" : m.version_compatibility)}</span>
                <span class="tag">${escapeHtml(m.verification_badge)}</span>
              </div>
              <h3 class="match-title">${escapeHtml(m.title)}</h3>
            </div>
            <div class="ring-wrap">
              <div class="ring ${ringCls}" style="--p:${m.confidence_score}"><span>${m.confidence_score}%</span></div>
              <span class="ring-label">How sure</span>
            </div>
          </div>
          <div class="why"><strong>Why it matched:</strong> ${escapeHtml(m.why_it_matched)}</div>
          ${m.watch_outs ? `<div class="watch"><strong>Watch out:</strong> ${escapeHtml(m.watch_outs)}</div>` : ""}
          ${
            steps.length
              ? `<details><summary>Show ${steps.length} step${steps.length > 1 ? "s" : ""} to try</summary><div class="cmds">${steps
                  .map((st) => `<div class="cmd"><span>${escapeHtml(st)}</span><button class="copy-mini" data-copy="${escapeHtml(st)}">Copy</button></div>`)
                  .join("")}</div></details>`
              : ""
          }
          <details><summary>Why this score?</summary><div class="bars">
            ${bar("Same meaning", bd.semantic_relevance ?? 0)}
            ${bar("Same errors", bd.entity_error_overlap ?? 0)}
            ${bar("Version fit", bd.version_alignment ?? 0)}
            ${bar("Fix proven", bd.resolution_validity ?? 0)}
          </div></details>
          <div class="match-foot">
            <button class="btn btn-ghost btn-sm src-btn" data-id="${escapeHtml(m.record_id)}">See source</button>
            <div class="fb">
              <button class="btn btn-ghost btn-sm fb-btn ${given.helpful ? "on" : ""}" data-id="${escapeHtml(m.record_id)}" data-action="helpful">👍 Helpful</button>
              <button class="btn btn-ghost btn-sm fb-btn ${given.link_duplicate ? "on" : ""}" data-id="${escapeHtml(m.record_id)}" data-action="link_duplicate">🔗 Link</button>
              <button class="btn btn-ghost btn-sm fb-btn ${given.flag_gap ? "on" : ""}" data-id="${escapeHtml(m.record_id)}" data-action="flag_gap" title="Tell the team our knowledge is missing or wrong here">🚩 Missing info</button>
            </div>
          </div>
        </article>`;
    })
    .join("");

  box.querySelectorAll(".copy-mini").forEach((btn) => btn.addEventListener("click", () => copyText(btn.dataset.copy, "Step copied")));
  box.querySelectorAll(".src-btn").forEach((btn) => btn.addEventListener("click", () => openSourceModal(btn.dataset.id)));
  box.querySelectorAll(".fb-btn").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const id = btn.dataset.id;
      state.feedbackGiven[id] = { ...(state.feedbackGiven[id] || {}), [btn.dataset.action]: true };
      btn.classList.add("on");
      await submitFeedback(id, btn.dataset.action);
    })
  );
}

function openSourceModal(recordId) {
  const m = state.currentBriefing?.matches.find((x) => x.record_id === recordId);
  if (!m) return;
  $("modalCategory").textContent = `${(CATEGORY[m.category] || {}).label || m.category} · ${m.source_url || ""}`;
  $("modalTitle").textContent = `${m.record_id} · ${m.title}`;
  $("modalBody").innerHTML = `<pre>${escapeHtml(JSON.stringify(m.raw_record, null, 2))}</pre>`;
  $("sourceModal").classList.remove("hidden");
}

// ===================================================================
// Step 4 — action plan
// ===================================================================

function renderPlan(b) {
  const steps = b.recommended_action_plan || [];
  const checks = state.completedSteps[b.ticket_id] || {};
  $("actionPlanList").innerHTML = steps
    .map((st, i) => {
      const reject = /^(REJECT|Do NOT|DO NOT)/i.test(st);
      return `<li class="plan-item ${checks[i] ? "done" : ""} ${reject ? "reject" : ""}" data-i="${i}" role="checkbox" aria-checked="${Boolean(checks[i])}" tabindex="0">
        <span class="plan-check">✓</span><span class="plan-num">${i + 1}</span><span class="plan-text">${escapeHtml(st)}</span></li>`;
    })
    .join("");

  const update = () => {
    const cur = state.completedSteps[b.ticket_id] || {};
    const done = steps.filter((_, i) => cur[i]).length;
    $("checklistProgress").textContent = `${done} / ${steps.length} done`;
    $("checklistBar").style.width = steps.length ? `${(done / steps.length) * 100}%` : "0";
    renderFootInfo();
  };
  update();

  $("actionPlanList").querySelectorAll(".plan-item").forEach((li) => {
    const toggle = () => {
      const i = Number(li.dataset.i);
      state.completedSteps[b.ticket_id] = state.completedSteps[b.ticket_id] || {};
      const on = !state.completedSteps[b.ticket_id][i];
      state.completedSteps[b.ticket_id][i] = on;
      localStorage.setItem(LOCAL_CHECKS_KEY, JSON.stringify(state.completedSteps));
      li.classList.toggle("done", on);
      li.setAttribute("aria-checked", String(on));
      update();
    };
    li.addEventListener("click", toggle);
    li.addEventListener("keydown", (e) => {
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        toggle();
      }
    });
  });
}

// ===================================================================
// Step 5 — reply and summary
// ===================================================================

function renderDoneCard() {
  const b = state.currentBriefing;
  if (!b) return;
  const m = b.matches || [];
  const steps = b.recommended_action_plan || [];
  const cur = state.completedSteps[b.ticket_id] || {};
  const top = m[0];
  const rows = [
    ["Ticket", b.ticket_id],
    ["Product & version", `${b.signals.component} ${b.signals.version}`],
    ["Best match", top ? `${top.record_id} (${top.confidence_score}%)` : "None"],
    ["Happening now", b.has_active_peer_incident ? "Yes, linked cases" : "No"],
    ["Steps done", `${steps.filter((_, i) => cur[i]).length} / ${steps.length}`],
    ["Reply", state.replyApproved ? "Approved" : "Draft"],
  ];
  $("doneList").innerHTML = rows.map(([k, v]) => `<li><span>${escapeHtml(k)}</span><strong>${escapeHtml(v)}</strong></li>`).join("");
  $("doneCard").classList.toggle("approved", state.replyApproved);
}

function startNewTicket() {
  state.currentBriefing = null;
  state.stepsDone = 0;
  state.replyApproved = false;
  state.activePresetKey = null;
  $("ticketIdInput").value = "CASE-NEW";
  $("problemInput").value = "";
  ["overrideComponent", "overrideVersion", "overrideResource", "overrideEnv"].forEach((id) => ($(id).value = ""));
  $("ticketChip").classList.add("hidden");
  renderPresets();
  goStep(1);
  $("problemInput").focus();
}

// ===================================================================
// Feedback / activity log
// ===================================================================

async function submitFeedback(recordId, action, notes = null) {
  const ticketId = state.currentBriefing?.ticket_id || $("ticketIdInput").value || "CASE-NEW";
  const payload = { ticket_id: ticketId, record_id: recordId, action, notes, tsr_name: AGENT_NAME };
  await fetchJsonWithFallback(
    "/api/feedback",
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) },
    () => {
      const rec = { ...payload, id: `FB-${state.localAuditLog.length + 1}`, timestamp_utc: new Date().toISOString().replace("T", " ").slice(0, 19) + " UTC" };
      state.localAuditLog.unshift(rec);
      localStorage.setItem(LOCAL_AUDIT_KEY, JSON.stringify(state.localAuditLog));
      return rec;
    }
  );
  await refreshAuditLog();
  const labels = {
    helpful: `Marked ${recordId} as helpful`,
    link_duplicate: `Linked ${ticketId} to ${recordId}`,
    flag_gap: `Reported missing info on ${recordId}`,
    escalate_engineering: `Sent ${ticketId} to engineering`,
    approved_reply: `Reply for ${ticketId} approved and saved`,
    added_knowledge: `Added ${recordId} to the knowledge base`,
  };
  showToast(labels[action] || "Saved");
}

const ACTION_LABEL = {
  helpful: "marked helpful",
  link_duplicate: "linked as duplicate",
  flag_gap: "reported missing info",
  escalate_engineering: "escalated to engineering",
  approved_reply: "approved reply",
  added_knowledge: "added knowledge",
};

async function refreshAuditLog() {
  const logs = await fetchJsonWithFallback("/api/feedback", {}, () => state.localAuditLog);
  $("auditCountBadge").textContent = logs.length;
  $("auditLogList").innerHTML = logs.length
    ? logs
        .map(
          (it) => `<div class="audit-item">
            <div><strong>${escapeHtml(it.ticket_id)}</strong> · ${escapeHtml(ACTION_LABEL[it.action] || String(it.action).replaceAll("_", " "))} → <code>${escapeHtml(it.record_id)}</code></div>
            ${it.notes ? `<div class="muted">${escapeHtml(it.notes)}</div>` : ""}
            <div class="audit-meta">${escapeHtml(it.tsr_name)} · ${escapeHtml(it.timestamp_utc)}</div></div>`
        )
        .join("")
    : `<p class="muted-sm">Nothing yet. Your actions will show up here.</p>`;
}

// ===================================================================
// Test results
// ===================================================================

async function loadTests() {
  const ev = await fetchJsonWithFallback("/api/evaluation", {}, () => ({
    summary: null,
    rows: window.LocalTriageEngine.getCoverageMatrix().map((r) => ({ ...r, status: "Not measured (offline)" })),
  }));
  const rows = ev.rows || [];
  const s = ev.summary;
  $("kpiTotal").textContent = rows.length;
  $("kpiPassRate").textContent = s ? `${s.scenarios_passed}/${s.scenarios} pass · ${s.checks_passed}/${s.checks_total} checks` : "Offline: not measured";
  $("kpiPassRate").classList.toggle("kpi-success", Boolean(s && s.scenarios_passed === s.scenarios));

  $("coverageMatrixBody").innerHTML = rows
    .map(
      (r) => `<tr>
        <td><strong>${escapeHtml(r.scenario_id)}</strong></td>
        <td><strong>${escapeHtml(r.category)}</strong></td>
        <td>${escapeHtml(r.input_summary)}</td>
        <td>${escapeHtml(r.expected_behavior)}</td>
        <td>${escapeHtml(r.guardrail_verified)}</td>
        <td><span class="tag ${r.status === "PASS" ? "tag-ok" : "tag-warn"}">${escapeHtml(r.status)}</span>
          ${r.checks_passed ? `<span class="meta">checks ${escapeHtml(r.checks_passed)} · top-3 ${escapeHtml(r.hit_at_3)}</span>` : ""}
          ${r.failures && r.failures.length ? `<span class="meta">${escapeHtml(r.failures.join("; "))}</span>` : ""}</td>
        <td><button class="btn btn-ghost btn-sm run-btn" data-preset="${escapeHtml(r.preset_key)}">Run →</button></td>
      </tr>`
    )
    .join("");

  $("coverageMatrixBody").querySelectorAll(".run-btn").forEach((btn) =>
    btn.addEventListener("click", async () => {
      if (!fillFromPreset(btn.dataset.preset)) return;
      showView("wizard");
      goStep(1);
      if (await runTriage()) {
        markStepDone(1);
        goStep(2);
      }
    })
  );
}

// ===================================================================
// Knowledge base
// ===================================================================

async function loadKnowledge() {
  state.knowledgeData = await fetchJsonWithFallback("/api/knowledge", {}, () => window.LocalTriageEngine.getKnowledge());
  renderKnowledge();
}

function renderKnowledge() {
  if (!state.knowledgeData) return;
  const q = state.kbSearchQuery.toLowerCase().trim();
  const meta = {
    active_cases: { label: "Happening now", tag: "tag-live" },
    known_bugs: { label: "Known bug", tag: "tag-bug" },
    playbooks: { label: "Fix guide", tag: "tag-guide" },
    past_cases: { label: "Solved before", tag: "tag-past" },
  };
  const cards = [];
  for (const [repo, items] of Object.entries(state.knowledgeData)) {
    if (state.kbFilterRepo !== "all" && state.kbFilterRepo !== repo) continue;
    for (const it of items) {
      if (q && !JSON.stringify(it).toLowerCase().includes(q)) continue;
      const mt = meta[repo] || { label: repo, tag: "" };
      const versions = it.applicable_versions || it.affected_versions || (it.version ? [it.version] : []);
      const status = it.status || it.approval_status || it.resolution_status || "";
      const summary = it.summary || it.root_cause || it.description || it.resolution || "";
      const steps = it.steps || [];
      cards.push(`<article class="card kb-card">
        <div class="match-tags">
          <span class="tag ${mt.tag}">${escapeHtml(mt.label)}</span>
          <span class="tag tag-mono">${escapeHtml(it.id)}</span>
          <span class="tag">${escapeHtml(it.component || "All")}</span>
          ${versions.length ? `<span class="tag">${escapeHtml(versions.join(", "))}</span>` : ""}
          ${status ? `<span class="tag">${escapeHtml(status)}</span>` : ""}
        </div>
        <h4>${escapeHtml(it.title)}</h4>
        ${summary ? `<p class="kb-summary">${escapeHtml(summary)}</p>` : ""}
        ${steps.length ? `<ol class="kb-steps">${steps.slice(0, 3).map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ol>` : ""}
        <details><summary>View full record</summary><pre>${escapeHtml(JSON.stringify(it, null, 2))}</pre></details>
      </article>`);
    }
  }
  $("knowledgeGrid").innerHTML = cards.length ? cards.join("") : `<div class="empty">No records match your search.</div>`;
}

async function handleAddKb(e) {
  e.preventDefault();
  const raw = $("kbStepsInput").value.trim();
  const payload = {
    repo: $("kbRepoSelect").value,
    id: $("kbIdInput").value.trim(),
    component: $("kbComponentInput").value.trim(),
    version: $("kbVersionInput").value.trim(),
    title: $("kbTitleInput").value.trim(),
    summary: $("kbSummaryInput").value.trim(),
    steps: raw ? raw.split("\n").map((s) => s.trim()).filter(Boolean) : [],
  };
  try {
    await fetchJsonWithFallback(
      "/api/knowledge",
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) },
      () => window.LocalTriageEngine.addKnowledgeRecord(payload)
    );
    if (state.backendOnline) {
      try {
        window.LocalTriageEngine.addKnowledgeRecord(payload); // keep offline engine in sync
      } catch {
        /* already present */
      }
    }
    $("addKbModal").classList.add("hidden");
    $("addKbForm").reset();
    await loadKnowledge();
    await submitFeedback(payload.id, "added_knowledge", `Added ${payload.title} (${payload.version})`);
  } catch (err) {
    showToast(`Could not add record: ${err.message}`);
  }
}

// ===================================================================
// Start-up
// ===================================================================

function closeOverlays() {
  ["sourceModal", "addKbModal", "activityDrawer"].forEach((id) => $(id).classList.add("hidden"));
}

async function init() {
  // Wizard
  $("nextBtn").addEventListener("click", onNext);
  $("backBtn").addEventListener("click", onBack);
  document.querySelectorAll(".wnav").forEach((btn) => btn.addEventListener("click", () => goStep(Number(btn.dataset.step))));
  document.querySelectorAll("[data-goto]").forEach((btn) => btn.addEventListener("click", () => goStep(Number(btn.dataset.goto))));
  document.querySelectorAll(".side-link[data-view]").forEach((btn) => btn.addEventListener("click", () => showView(btn.dataset.view)));

  $("clearInputBtn").addEventListener("click", () => {
    state.activePresetKey = null;
    $("ticketIdInput").value = "CASE-NEW";
    $("problemInput").value = "";
    ["overrideComponent", "overrideVersion", "overrideResource", "overrideEnv"].forEach((id) => ($(id).value = ""));
    renderPresets();
    $("problemInput").focus();
  });
  $("problemInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) onNext();
  });

  // Step 2
  $("toggleSpansBtn").addEventListener("click", () => {
    const hidden = $("signalSpansBox").classList.toggle("hidden");
    $("toggleSpansBtn").textContent = hidden ? "Show where each detail came from" : "Hide source quotes";
  });

  // Step 3
  document.querySelectorAll("#categoryFilterBar .pill").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.selectedCategory = btn.dataset.cat;
      document.querySelectorAll("#categoryFilterBar .pill").forEach((p) => p.classList.toggle("active", p === btn));
      renderMatchCards();
    })
  );
  $("hideOutdatedToggle").addEventListener("change", (e) => {
    state.hideOutdated = e.target.checked;
    renderMatchCards();
  });

  // Step 4
  $("escalateBtn").addEventListener("click", () => {
    const sig = state.currentBriefing?.signals?.error_signatures?.join(", ") || "Novel / unresolved pattern";
    submitFeedback("ENG-ESCALATION", "escalate_engineering", `Escalated with PB-001 checklist (${sig})`);
  });

  // Step 5
  $("copyDraftBtn").addEventListener("click", () => copyText($("draftReplyBox").value, "Reply copied"));
  $("approveDraftBtn").addEventListener("click", async () => {
    const text = $("draftReplyBox").value.trim();
    await submitFeedback("CUSTOMER-REPLY", "approved_reply", `Approved draft (${text.length} chars)`);
    state.replyApproved = true;
    markStepDone(5);
    renderDoneCard();
    renderFootInfo();
  });
  $("newTicketBtn").addEventListener("click", startNewTicket);

  // Overlays
  $("openActivityBtn").addEventListener("click", () => $("activityDrawer").classList.remove("hidden"));
  $("closeActivityBtn").addEventListener("click", () => $("activityDrawer").classList.add("hidden"));
  $("closeModalBtn").addEventListener("click", () => $("sourceModal").classList.add("hidden"));
  $("openAddKbModalBtn").addEventListener("click", () => $("addKbModal").classList.remove("hidden"));
  $("closeAddKbModalBtn").addEventListener("click", () => $("addKbModal").classList.add("hidden"));
  ["sourceModal", "addKbModal", "activityDrawer"].forEach((id) =>
    $(id).addEventListener("click", (e) => {
      if (e.target.id === id) $(id).classList.add("hidden");
    })
  );
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeOverlays();
  });
  $("addKbForm").addEventListener("submit", handleAddKb);

  // Knowledge base filters
  $("knowledgeSearchInput").addEventListener("input", (e) => {
    state.kbSearchQuery = e.target.value;
    renderKnowledge();
  });
  document.querySelectorAll("#kbRepoTabs .pill").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.kbFilterRepo = btn.dataset.repo;
      document.querySelectorAll("#kbRepoTabs .pill").forEach((p) => p.classList.toggle("active", p === btn));
      renderKnowledge();
    })
  );

  // Data
  const [health, presets] = await Promise.all([
    fetchJsonWithFallback("/api/health", {}, () => window.LocalTriageEngine.getHealth()),
    fetchJsonWithFallback("/api/presets", {}, () => window.LocalTriageEngine.getPresets()),
  ]);
  updateConnectionPill(health.total_records);
  state.presets = presets;
  renderPresetFilter();
  fillFromPreset("scenario_1"); // start with the brief's example ticket ready to analyze
  goStep(1);

  await Promise.all([loadTests(), loadKnowledge(), refreshAuditLog()]);

  // Deep links for demos: ?preset=scenario_2&step=3  or  ?view=tests
  const params = new URLSearchParams(window.location.search);
  if (params.get("preset")) fillFromPreset(params.get("preset"));
  const wantStep = Number(params.get("step") || 1);
  if (wantStep > 1 && (await runTriage())) {
    for (let i = 1; i < wantStep; i++) markStepDone(i);
    goStep(Math.min(5, wantStep));
  }
  if (["how", "tests", "kb"].includes(params.get("view"))) showView(params.get("view"));
}

init();
