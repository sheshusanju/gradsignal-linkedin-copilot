const STORAGE_KEY = "gradsignal_llm_settings_v1";

let providersCatalog = {};
let sampleJobs = [];
let lastAnalysis = null;
let currentProfile = null;

function loadLocalLLMSettings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveLocalLLMSettings(settings) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
}

function llmHeaders() {
  const s = loadLocalLLMSettings();
  if (!s) return {};
  const h = {};
  if (s.provider) h["X-LLM-Provider"] = s.provider;
  if (s.api_key) h["X-LLM-Api-Key"] = s.api_key;
  if (s.model) h["X-LLM-Model"] = s.model;
  if (s.base_url) h["X-LLM-Base-Url"] = s.base_url;
  return h;
}

async function apiFetch(url, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...llmHeaders(),
    ...(options.headers || {}),
  };
  const resp = await fetch(url, { ...options, headers });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(text || `HTTP ${resp.status}`);
  }
  return resp.json();
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function bindTabs() {
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".nav-tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
      if (btn.dataset.tab === "pipeline") refreshPipeline();
      if (btn.dataset.tab === "profile") loadProfile();
    });
  });
}

async function refreshKeyStatus() {
  const status = await apiFetch("/api/settings");
  const dot = document.getElementById("keyStatusDot");
  const txt = document.getElementById("keyStatusText");
  if (status.ai_enabled) {
    dot.className = "status-dot ok";
    txt.textContent = `AI Live: ${status.provider_label}`;
  } else {
    dot.className = "status-dot warn";
    txt.textContent = "Add AI Key (Preview Mode)";
  }
  return status;
}

async function initSettingsModal() {
  providersCatalog = await apiFetch("/api/settings/providers");
  const modal = document.getElementById("keyModal");
  const providerSel = document.getElementById("llmProvider");
  const modelInp = document.getElementById("llmModel");
  const baseInp = document.getElementById("llmBaseUrl");
  const keyInp = document.getElementById("llmApiKey");
  const resultBox = document.getElementById("keyTestResult");

  const applyDefaults = (prov) => {
    const def = providersCatalog[prov] || {};
    modelInp.value = def.model || "";
    baseInp.value = def.base_url || "";
  };

  providerSel.addEventListener("change", () => applyDefaults(providerSel.value));

  document.getElementById("openKeyModalBtn").addEventListener("click", async () => {
    const local = loadLocalLLMSettings();
    const server = await refreshKeyStatus();
    const prov = local?.provider || server.provider || "google_ai";
    providerSel.value = prov;
    modelInp.value = local?.model || server.model || "";
    baseInp.value = local?.base_url || server.base_url || "";
    keyInp.value = local?.api_key || "";
    resultBox.textContent = server.has_key
      ? `Active key: ${server.masked_key || "browser session"}`
      : "No API key active yet.";
    modal.classList.remove("hidden");
  });

  document.getElementById("closeKeyModalBtn").addEventListener("click", () => {
    modal.classList.add("hidden");
  });

  document.getElementById("toggleKeyVisBtn").addEventListener("click", () => {
    const isPass = keyInp.type === "password";
    keyInp.type = isPass ? "text" : "password";
    document.getElementById("toggleKeyVisBtn").textContent = isPass ? "Hide" : "Show";
  });

  const gatherPayload = () => ({
    provider: providerSel.value,
    model: modelInp.value.trim(),
    base_url: baseInp.value.trim(),
    api_key: keyInp.value.trim(),
    save_to_env: document.getElementById("saveToEnvCheck").checked,
  });

  document.getElementById("testKeyBtn").addEventListener("click", async () => {
    resultBox.textContent = "Testing connection...";
    try {
      const res = await apiFetch("/api/settings/test-key", {
        method: "POST",
        body: JSON.stringify(gatherPayload()),
      });
      resultBox.style.color = res.ok ? "#6ee7b7" : "#fca5a5";
      resultBox.textContent = res.message;
    } catch (err) {
      resultBox.style.color = "#fca5a5";
      resultBox.textContent = err.message;
    }
  });

  document.getElementById("saveKeyBtn").addEventListener("click", async () => {
    const payload = gatherPayload();
    saveLocalLLMSettings({
      provider: payload.provider,
      model: payload.model,
      base_url: payload.base_url,
      api_key: payload.api_key,
    });
    await apiFetch("/api/settings/save", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    await refreshKeyStatus();
    resultBox.style.color = "#6ee7b7";
    resultBox.textContent = "Settings activated!";
    setTimeout(() => modal.classList.add("hidden"), 450);
  });
}

async function initSamples() {
  sampleJobs = await apiFetch("/api/jobs/samples");
  const select = document.getElementById("sampleJobSelect");
  sampleJobs.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = s.label;
    select.appendChild(opt);
  });

  select.addEventListener("change", () => {
    const found = sampleJobs.find((s) => s.id === select.value);
    if (!found) return;
    const j = found.job;
    document.getElementById("jobTitle").value = j.title;
    document.getElementById("jobCompany").value = j.company;
    document.getElementById("jobLocation").value = j.location;
    document.getElementById("jobLevel").value = j.listed_level;
    document.getElementById("jobUrl").value = j.url;
    document.getElementById("jobDescription").value = j.description;
    document.getElementById("jobQuestions").value = (j.screening_questions || []).join("\n");
  });
}

function copyButtonHtml(text, label = "Copy") {
  return `<button class="btn small ghost copy-btn" data-copy="${escapeHtml(text)}" type="button">${label}</button>`;
}

function bindCopyButtons(root) {
  root.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await navigator.clipboard.writeText(btn.dataset.copy);
      const prev = btn.textContent;
      btn.textContent = "Copied!";
      setTimeout(() => (btn.textContent = prev), 1200);
    });
  });
}

function renderAnalysis(res) {
  lastAnalysis = res;
  document.getElementById("resultsEmpty").classList.add("hidden");
  const content = document.getElementById("resultsContent");
  content.classList.remove("hidden");

  const banner = document.getElementById("verdictBanner");
  const isTrap = res.verdict === "SKIP_TRAP";
  banner.className = `verdict-banner ${isTrap ? "trap" : "good"}`;

  const badge = document.getElementById("verdictBadge");
  badge.textContent = res.verdict;
  badge.className = `badge ${isTrap ? "trap" : ""}`;

  document.getElementById("analysisModeBadge").textContent = res.analysis_mode;
  document.getElementById("expDetectedBadge").textContent = res.experience_required_detected;
  document.getElementById("resJobHeader").textContent = `${res.title} @ ${res.company}`;
  document.getElementById("resVerdictSummary").textContent = res.verdict_summary;
  document.getElementById("resRoiScore").textContent = res.apply_roi_score;

  const fallbackEl = document.getElementById("resFallbackNotice");
  if (res.ai_fallback_reason) {
    fallbackEl.textContent = `AI fallback active: ${res.ai_fallback_reason}`;
    fallbackEl.classList.remove("hidden");
  } else {
    fallbackEl.classList.add("hidden");
  }

  const trapsEl = document.getElementById("trapsList");
  trapsEl.innerHTML = res.trap_flags.length
    ? res.trap_flags
        .map(
          (f) => `
      <div class="item-box">
        <div class="actions-row">
          <span class="badge ${f.severity === "high" ? "trap" : "warn"}">${escapeHtml(f.severity.toUpperCase())}</span>
          <strong>${escapeHtml(f.code)}</strong>
        </div>
        <p>${escapeHtml(f.explanation)}</p>
        <p class="muted">Quote: "${escapeHtml(f.evidence_quote)}"</p>
      </div>`
        )
        .join("")
    : `<div class="item-box">No hidden seniority traps or unpaid/bond red flags detected.</div>`;

  const auditEl = document.getElementById("auditList");
  auditEl.innerHTML = res.requirement_audit
    .map((r) => {
      const cls =
        r.status === "verified_proof" ? "" : r.status === "bridgeable_gap" ? "warn" : "trap";
      return `
      <div class="item-box">
        <div class="actions-row">
          <strong>${escapeHtml(r.requirement)}</strong>
          <span class="badge ${cls}">${escapeHtml(r.status)}</span>
        </div>
        <p class="muted">${escapeHtml(r.explanation)}</p>
      </div>`;
    })
    .join("");

  const bulletsEl = document.getElementById("bulletsList");
  bulletsEl.innerHTML = res.tailored_bullets
    .map(
      (b) => `
    <div class="item-box">
      <div class="actions-row" style="justify-content: space-between;">
        <span><strong>${escapeHtml(b.source_label)}</strong> <code>${escapeHtml(b.source_id)}</code></span>
        <div>
          <span class="badge ${b.grounded ? "" : "trap"}">${b.grounded ? "Grounded" : "Check Claim"}</span>
          ${copyButtonHtml(b.tailored_bullet, "Copy Bullet")}
        </div>
      </div>
      <p class="diff-orig">- ${escapeHtml(b.original_bullet)}</p>
      <p class="diff-new">+ ${escapeHtml(b.tailored_bullet)}</p>
      ${
        b.hallucination_warnings.length
          ? `<p class="fallback-note">${escapeHtml(b.hallucination_warnings.join(" | "))}</p>`
          : ""
      }
    </div>`
    )
    .join("");

  const outreachEl = document.getElementById("outreachList");
  outreachEl.innerHTML = res.outreach_messages
    .map(
      (m) => `
    <div class="item-box">
      <div class="actions-row" style="justify-content: space-between;">
        <strong>${escapeHtml(m.persona.replace("_", " ").toUpperCase())}</strong>
        <span class="badge subtle">${m.char_count} / ${m.char_limit} chars</span>
      </div>
      <p>${escapeHtml(m.message)}</p>
      <p class="muted">Hook: ${escapeHtml(m.hook_reason)}</p>
      ${copyButtonHtml(m.message, "Copy Note")}
    </div>`
    )
    .join("");

  const cadenceEl = document.getElementById("cadenceList");
  cadenceEl.innerHTML = res.followup_cadence
    .map(
      (c) => `
    <div class="item-box">
      <span class="badge subtle">Day ${c.day_offset}</span>
      <h4 style="margin: 6px 0;">${escapeHtml(c.stage_name)}</h4>
      <p class="muted">${escapeHtml(c.action_summary)}</p>
    </div>`
    )
    .join("");

  const qaEl = document.getElementById("qaList");
  qaEl.innerHTML = res.screening_answers
    .map(
      (q) => `
    <div class="item-box">
      <div class="actions-row" style="justify-content: space-between;">
        <strong>${escapeHtml(q.question)}</strong>
        ${copyButtonHtml(q.answer, "Copy Answer")}
      </div>
      <p>${escapeHtml(q.answer)}</p>
      <p class="muted">Sources: ${escapeHtml(q.grounded_sources.join(", ") || "profile")}</p>
    </div>`
    )
    .join("");

  bindCopyButtons(content);
}

function initAnalyzerForm() {
  document.getElementById("analyzeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("analyzeBtn");
    btn.disabled = true;
    btn.textContent = "Analyzing...";
    try {
      const qRaw = document.getElementById("jobQuestions").value.trim();
      const questions = qRaw
        ? qRaw.split("\n").map((s) => s.trim()).filter(Boolean)
        : [];
      const payload = {
        title: document.getElementById("jobTitle").value.trim(),
        company: document.getElementById("jobCompany").value.trim(),
        location: document.getElementById("jobLocation").value.trim() || "Unspecified",
        listed_level: document.getElementById("jobLevel").value,
        url: document.getElementById("jobUrl").value.trim(),
        description: document.getElementById("jobDescription").value.trim(),
        screening_questions: questions,
      };
      const res = await apiFetch("/api/jobs/analyze", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderAnalysis(res);
    } catch (err) {
      alert(`Analysis failed: ${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "Run Fresher Audit & AI Copilot";
    }
  });

  document.getElementById("clearJobBtn").addEventListener("click", () => {
    document.getElementById("analyzeForm").reset();
    document.getElementById("sampleJobSelect").value = "";
  });

  document.querySelectorAll("[data-track-status]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!lastAnalysis) return;
      const status = btn.dataset.trackStatus;
      await apiFetch("/api/applications", {
        method: "POST",
        body: JSON.stringify({
          job_id: lastAnalysis.job_id,
          title: lastAnalysis.title,
          company: lastAnalysis.company,
          location: lastAnalysis.location,
          url: lastAnalysis.url,
          status,
          apply_roi_score: lastAnalysis.apply_roi_score,
          verdict: lastAnalysis.verdict,
        }),
      });
      const fb = document.getElementById("trackFeedback");
      fb.textContent = `Logged as "${status}"`;
      setTimeout(() => (fb.textContent = ""), 2500);
    });
  });
}

async function refreshPipeline() {
  const [apps, metrics] = await Promise.all([
    apiFetch("/api/applications"),
    apiFetch("/api/applications/metrics/summary"),
  ]);

  document.getElementById("kpiStrip").innerHTML = `
    <div class="kpi-card"><span>Total Tracked</span><strong>${metrics.total_tracked}</strong></div>
    <div class="kpi-card"><span>Applied / Outreach</span><strong>${metrics.applied_or_outreach}</strong></div>
    <div class="kpi-card"><span>Traps Avoided</span><strong>${metrics.traps_avoided}</strong></div>
    <div class="kpi-card"><span>Avg Apply ROI</span><strong>${metrics.avg_roi_score}</strong></div>
    <div class="kpi-card"><span>Interviews / Offers</span><strong>${metrics.interviews}</strong></div>
  `;

  const list = document.getElementById("pipelineList");
  if (!apps.length) {
    list.innerHTML = `<div class="item-box muted">No tracked jobs yet. Analyze a job and click "Log as Applied" or "Save for Later".</div>`;
    return;
  }

  const statuses = [
    "saved",
    "tailored",
    "applied",
    "outreach_sent",
    "interview",
    "offer",
    "rejected",
    "skipped_trap",
  ];

  list.innerHTML = apps
    .map(
      (a) => `
    <div class="pipeline-row">
      <div>
        <strong>${escapeHtml(a.title)}</strong> @ ${escapeHtml(a.company)}
        <div class="muted">
          ROI: ${a.apply_roi_score}/100 | Verdict: ${escapeHtml(a.verdict)} | Follow-up Stage: ${a.followup_stage}
          ${a.next_followup_at ? `| Next Follow-up: ${escapeHtml(a.next_followup_at.slice(0, 10))}` : ""}
        </div>
      </div>
      <div class="actions-row">
        <select class="status-select" data-app-id="${escapeHtml(a.id)}">
          ${statuses
            .map(
              (s) =>
                `<option value="${s}" ${s === a.status ? "selected" : ""}>${s}</option>`
            )
            .join("")}
        </select>
        <button class="btn small ghost bump-btn" data-app-id="${escapeHtml(a.id)}" data-stage="${a.followup_stage + 1}" type="button">
          Advance Follow-Up
        </button>
        <button class="btn small danger-ghost del-btn" data-app-id="${escapeHtml(a.id)}" type="button">
          Remove
        </button>
      </div>
    </div>`
    )
    .join("");

  list.querySelectorAll(".status-select").forEach((sel) => {
    sel.addEventListener("change", async () => {
      await apiFetch(`/api/applications/${sel.dataset.appId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: sel.value }),
      });
      refreshPipeline();
    });
  });

  list.querySelectorAll(".bump-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/applications/${btn.dataset.appId}`, {
        method: "PATCH",
        body: JSON.stringify({ followup_stage: Number(btn.dataset.stage) }),
      });
      refreshPipeline();
    });
  });

  list.querySelectorAll(".del-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/applications/${btn.dataset.appId}`, { method: "DELETE" });
      refreshPipeline();
    });
  });
}

async function loadProfile() {
  currentProfile = await apiFetch("/api/profile");
  document.getElementById("profName").value = currentProfile.full_name || "";
  document.getElementById("profHeadline").value = currentProfile.headline || "";
  document.getElementById("profGradYear").value = currentProfile.graduation_year || 2026;
  document.getElementById("profDegree").value = currentProfile.degree || "";
  document.getElementById("profUniversity").value = currentProfile.university || "";
  document.getElementById("profAuth").value = currentProfile.work_authorization || "";
  document.getElementById("profNotice").value = currentProfile.notice_period || "";
  document.getElementById("profComp").value = currentProfile.expected_compensation || "";
  document.getElementById("profSkills").value = (currentProfile.skills || []).join(", ");
  document.getElementById("profJsonEditor").value = JSON.stringify(
    {
      experiences: currentProfile.experiences,
      projects: currentProfile.projects,
      certifications: currentProfile.certifications,
    },
    null,
    2
  );
}

function initProfileHandlers() {
  document.getElementById("saveProfileBtn").addEventListener("click", async () => {
    const fb = document.getElementById("profileFeedback");
    try {
      const parsed = JSON.parse(document.getElementById("profJsonEditor").value);
      const updated = {
        ...(currentProfile || { id: "default", target_roles: [] }),
        full_name: document.getElementById("profName").value.trim(),
        headline: document.getElementById("profHeadline").value.trim(),
        graduation_year: Number(document.getElementById("profGradYear").value) || 2026,
        degree: document.getElementById("profDegree").value.trim(),
        university: document.getElementById("profUniversity").value.trim(),
        work_authorization: document.getElementById("profAuth").value.trim(),
        notice_period: document.getElementById("profNotice").value.trim(),
        expected_compensation: document.getElementById("profComp").value.trim(),
        skills: document
          .getElementById("profSkills")
          .value.split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        experiences: parsed.experiences || [],
        projects: parsed.projects || [],
        certifications: parsed.certifications || [],
      };
      currentProfile = await apiFetch("/api/profile", {
        method: "PUT",
        body: JSON.stringify(updated),
      });
      fb.textContent = "Profile saved!";
      setTimeout(() => (fb.textContent = ""), 2500);
    } catch (err) {
      fb.textContent = `Error: ${err.message}`;
    }
  });

  document.getElementById("resetProfileBtn").addEventListener("click", async () => {
    await apiFetch("/api/profile/reset-sample", { method: "POST" });
    await loadProfile();
  });

  document.getElementById("refreshPipelineBtn").addEventListener("click", refreshPipeline);
}

async function boot() {
  bindTabs();
  await Promise.all([refreshKeyStatus(), initSettingsModal(), initSamples(), loadProfile()]);
  initAnalyzerForm();
  initProfileHandlers();
}

boot();
