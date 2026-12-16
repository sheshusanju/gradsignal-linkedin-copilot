# GradSignal — LinkedIn Fresher Job Application Copilot

An **evidence-grounded, human-in-the-loop AI job application copilot** built specifically for **fresh graduates & early-career engineers** navigating LinkedIn.

Unlike fragile headless-browser Easy Apply spam bots (which risk LinkedIn account bans) or generic resume-rewriter wrappers (which hallucinate fake metrics), **GradSignal** focuses on high-ROI, honest, high-conversion job applications.

---

## What Makes GradSignal Different

| Capability | Typical Internet Projects | GradSignal |
|---|---|---|
| **LinkedIn Interaction** | Headless Selenium/Puppeteer auto-clickers that violate ToS | **Human-in-the-loop Chrome Extension (MV3)** reads only the active tab DOM & prefills visible Easy Apply fields for your review |
| **Fresher Filtering** | Keyword matching or vague `% match` scores | **Hidden-Seniority Trap Detector** flags "Entry Level" roles hiding `3+ years`, production SLA ownership, or service bonds |
| **Resume Tailoring** | Free-form LLM rewrites that invent metrics | **Zero-Hallucination Guard** diffs every rewrite against source profile IDs and flags ungrounded numbers or skills |
| **Networking** | Long robotic cover letters | **300-Char Micro-Outreach Sequencer** with persona hooks (`Alumni`, `Recruiter`, `Hiring Manager`, `Team Engineer`), anti-cliché linter, and a 3-stage follow-up cadence |
| **AI Setup** | Hardcoded to one SDK | **Smooth Multi-Provider Key Config** (Google AI, OpenAI, Groq, OpenRouter, Ollama, or Custom) configurable directly in the Web UI or `.env`, plus an offline **Heuristic Preview** fallback |

---

## Architecture

```text
+-----------------------------------+        +------------------------------------------+
|  LinkedIn Job Tab (Chrome MV3)    | -----> |  GradSignal FastAPI Backend (127.0.0.1)  |
|  - Reads visible JD & questions   |        |  - Trap Detector & Claim-vs-Evidence     |
|  - Prefills Easy Apply (no submit)|        |  - Hallucination-Guarded Bullet Tailor   |
+-----------------------------------+        |  - 300-Char Outreach & Follow-Up Engine  |
                                             |  - SQLite Pipeline & Analytics Store     |
+-----------------------------------+        +------------------------------------------+
|  Web Command Center (/)           | <---->                  |
|  - AI Key Modal + Live Key Tester |                         v
|  - Side-by-Side Bullet Diffs      |        +------------------------------------------+
|  - Pipeline & Follow-Up Queue     |        |  Configurable AI Provider                |
+-----------------------------------+        |  Google AI / OpenAI / Groq / Ollama      |
                                             +------------------------------------------+
```

---

## Quick Start

### 1. Create a Virtual Environment & Install Dependencies
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Add Your AI API Key (Two Smooth Options)
* **Option A — In the Web UI (Recommended):** Launch the server and click **Add AI Key** in the top-right header. Choose your provider (`Google AI`, `OpenAI`, `Groq`, `OpenRouter`, `Ollama`, or `Custom`), paste your key, click **Test Connection**, and activate (either for the browser session or saved locally to gitignored `.env`).
* **Option B — Via `.env`:**
  ```bash
  cp .env.example .env
  # Edit .env and set LLM_PROVIDER, LLM_API_KEY, and LLM_MODEL
  ```

> **No key yet?** GradSignal automatically runs in **Heuristic Preview** mode so you can explore sample fresher jobs, trap detection, bullet matching, and the pipeline immediately.

### 3. Start the Server
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8420 --reload
```
Open **http://127.0.0.1:8420** in your browser.

---

## Optional: Load the Chrome Extension (LinkedIn Sidekick)

1. Open `chrome://extensions` in Chrome / Edge / Brave.
2. Enable **Developer mode**.
3. Click **Load unpacked** and select the `extension/` directory in this repository.
4. Open any job posting on `https://www.linkedin.com/jobs/...`, click the **GradSignal Sidekick** extension icon, and click **Analyze Current LinkedIn Job**.
5. Open an **Easy Apply** modal and click **Prefill Open Easy Apply** to populate matching answers for your manual review before submitting.

---

## Running Tests

```bash
pytest -v
```

Tests cover:
- Hidden-seniority & bond trap detection (`tests/test_trap_detector.py`)
- Zero-hallucination numeric & skill verification (`tests/test_hallucination_guard.py`)
- Anti-cliché linting and 300-character LinkedIn note enforcement (`tests/test_outreach_linter.py`)
- End-to-end API pipeline, follow-up scheduling, and mocked LLM provider overrides (`tests/test_api_flow.py`)

---

## License

MIT
