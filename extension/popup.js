let latestAnalysis = null;
let activeTabId = null;

function setStatus(msg) {
  document.getElementById("statusMsg").textContent = msg;
}

async function loadSavedConfig() {
  const saved = await chrome.storage.local.get(["serverUrl", "provider", "apiKey"]);
  if (saved.serverUrl) document.getElementById("serverUrl").value = saved.serverUrl;
  if (saved.provider) document.getElementById("provider").value = saved.provider;
  if (saved.apiKey) document.getElementById("apiKey").value = saved.apiKey;
}

async function saveConfig() {
  await chrome.storage.local.set({
    serverUrl: document.getElementById("serverUrl").value.trim().replace(/\/$/, ""),
    provider: document.getElementById("provider").value,
    apiKey: document.getElementById("apiKey").value.trim(),
  });
}

document.getElementById("analyzeTabBtn").addEventListener("click", async () => {
  await saveConfig();
  setStatus("Reading active LinkedIn job tab...");

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id || !tab.url?.includes("linkedin.com/jobs")) {
    setStatus("Open a LinkedIn job posting (linkedin.com/jobs/...) first.");
    return;
  }
  activeTabId = tab.id;

  chrome.tabs.sendMessage(tab.id, { type: "GET_LINKEDIN_JOB" }, async (res) => {
    if (chrome.runtime.lastError || !res?.ok) {
      setStatus("Could not read job description on this tab. Scroll or select a job card.");
      return;
    }

    const serverUrl = document.getElementById("serverUrl").value.trim().replace(/\/$/, "");
    const provider = document.getElementById("provider").value;
    const apiKey = document.getElementById("apiKey").value.trim();

    setStatus("Running GradSignal fresher audit...");
    try {
      const headers = { "Content-Type": "application/json" };
      if (apiKey) {
        headers["X-LLM-Provider"] = provider;
        headers["X-LLM-Api-Key"] = apiKey;
      }
      const resp = await fetch(`${serverUrl}/api/jobs/analyze`, {
        method: "POST",
        headers,
        body: JSON.stringify(res.payload),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      latestAnalysis = await resp.json();
      renderPopupResult(latestAnalysis);
      setStatus(`Mode: ${latestAnalysis.analysis_mode}`);
    } catch (err) {
      setStatus(`Server unreachable at ${serverUrl}. Start GradSignal locally (${err.message}).`);
    }
  });
});

function renderPopupResult(data) {
  document.getElementById("output").classList.remove("hidden");
  document.getElementById("verdictLabel").textContent = data.verdict;
  document.getElementById("roleCompany").textContent = `${data.title} @ ${data.company}`;
  document.getElementById("roiScore").textContent = data.apply_roi_score;

  const trapsBox = document.getElementById("trapsBox");
  trapsBox.innerHTML = data.trap_flags.length
    ? `<strong>Trap Alerts (${data.trap_flags.length}):</strong><br/>` +
      data.trap_flags.map((t) => `• [${t.severity.toUpperCase()}] ${t.explanation}`).join("<br/>")
    : "<strong>No hidden seniority traps detected.</strong>";

  const note = data.outreach_messages?.[0];
  const noteBox = document.getElementById("noteBox");
  if (note) {
    noteBox.innerHTML = `<strong>${note.persona.toUpperCase()} Note (${note.char_count}/${note.char_limit}):</strong><p>${note.message}</p><button id="copyNoteBtn">Copy Note</button>`;
    document.getElementById("copyNoteBtn").addEventListener("click", async () => {
      await navigator.clipboard.writeText(note.message);
      setStatus("Referral note copied!");
    });
  }
}

document.getElementById("prefillBtn").addEventListener("click", () => {
  if (!activeTabId || !latestAnalysis) return;
  chrome.tabs.sendMessage(
    activeTabId,
    { type: "PREFILL_EASY_APPLY", qaPairs: latestAnalysis.screening_answers || [] },
    (res) => setStatus(res?.reason || "Done.")
  );
});

document.getElementById("logAppliedBtn").addEventListener("click", async () => {
  if (!latestAnalysis) return;
  const serverUrl = document.getElementById("serverUrl").value.trim().replace(/\/$/, "");
  await fetch(`${serverUrl}/api/applications`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      job_id: latestAnalysis.job_id,
      title: latestAnalysis.title,
      company: latestAnalysis.company,
      location: latestAnalysis.location,
      url: latestAnalysis.url,
      status: "applied",
      apply_roi_score: latestAnalysis.apply_roi_score,
      verdict: latestAnalysis.verdict,
    }),
  });
  setStatus("Logged as Applied in GradSignal pipeline!");
});

loadSavedConfig();
