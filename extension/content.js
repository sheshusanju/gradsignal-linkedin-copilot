/* Reads ONLY the currently visible LinkedIn job posting DOM on user demand. Never auto-submits. */

function firstText(selectors) {
  for (const sel of selectors) {
    const el = document.querySelector(sel);
    if (el && el.innerText && el.innerText.trim()) {
      return el.innerText.trim();
    }
  }
  return "";
}

function extractVisibleScreeningQuestions() {
  const modal = document.querySelector(".jobs-easy-apply-modal, [data-test-modal-id='easy-apply-modal']");
  if (!modal) return [];
  const labels = Array.from(modal.querySelectorAll("label, legend"));
  const questions = [];
  for (const lbl of labels) {
    const text = lbl.innerText.replace(/\s+/g, " ").trim();
    if (text && text.length > 4 && !questions.includes(text)) {
      questions.push(text);
    }
  }
  return questions.slice(0, 10);
}

function prefillEasyApplyInputs(qaPairs) {
  const modal = document.querySelector(".jobs-easy-apply-modal, [data-test-modal-id='easy-apply-modal']");
  if (!modal) {
    return { filled: 0, reason: "Open the Easy Apply modal first." };
  }

  let filled = 0;
  const groups = modal.querySelectorAll(".jobs-easy-apply-form-element, .fb-dash-form-element");
  for (const group of groups) {
    const labelEl = group.querySelector("label, legend");
    const inputEl = group.querySelector("input[type='text'], input[type='number'], textarea");
    if (!labelEl || !inputEl) continue;

    const labelText = labelEl.innerText.toLowerCase();
    const match = qaPairs.find((qa) => {
      const qWords = qa.question.toLowerCase().split(/\s+/).filter((w) => w.length > 3);
      return qWords.some((w) => labelText.includes(w));
    });
    if (!match) continue;

    inputEl.focus();
    inputEl.value = match.answer;
    inputEl.dispatchEvent(new Event("input", { bubbles: true }));
    inputEl.dispatchEvent(new Event("change", { bubbles: true }));
    filled += 1;
  }

  return { filled, reason: filled ? "Prefilled matching fields for your review." : "No matching empty text fields found." };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === "GET_LINKEDIN_JOB") {
    const title = firstText([
      ".job-details-jobs-unified-top-card__job-title h1",
      ".jobs-unified-top-card__job-title",
      "h1.t-24",
      "h1",
    ]);
    const company = firstText([
      ".job-details-jobs-unified-top-card__company-name a",
      ".job-details-jobs-unified-top-card__company-name",
      ".jobs-unified-top-card__company-name a",
      ".jobs-unified-top-card__company-name",
    ]);
    const location = firstText([
      ".job-details-jobs-unified-top-card__primary-description-container .tvm__text",
      ".jobs-unified-top-card__bullet",
    ]);
    const description = firstText([
      ".jobs-description__content .jobs-box__html-content",
      ".jobs-description-content__text",
      "#job-details",
    ]);

    sendResponse({
      ok: Boolean(description && description.length >= 20),
      payload: {
        title: title || "LinkedIn Role",
        company: company || "Company",
        location: location || "Unspecified",
        url: window.location.href,
        listed_level: "Entry level",
        description,
        screening_questions: extractVisibleScreeningQuestions(),
      },
    });
    return true;
  }

  if (msg?.type === "PREFILL_EASY_APPLY") {
    sendResponse(prefillEasyApplyInputs(msg.qaPairs || []));
    return true;
  }
});
