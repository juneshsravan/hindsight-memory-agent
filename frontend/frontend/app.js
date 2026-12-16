// Change this single value if the FastAPI server uses another address.
const API_BASE_URL = "http://127.0.0.1:8000";

const sampleDeals = [
  { id: "demo-001", client: "Greenleaf Hospital", industry: "Healthcare", proposal_text: "We will deliver soon.", result: "lost", weakness: "vague_timeline", reason: "The team could not confirm a delivery date.", reason_source: "client_said" },
  { id: "demo-002", client: "Nova Retail", industry: "Retail", proposal_text: "Pricing will be shared later.", result: "lost", weakness: "unclear_pricing", reason: "The buyer needed a clear budget before approval.", reason_source: "client_said" },
  { id: "demo-003", client: "Bluepeak School", industry: "Education", proposal_text: "Design by 10 Jan; launch by 14 Feb.", result: "won", weakness: "none", reason: "The buyer valued the clear delivery plan.", reason_source: "client_said" },
  { id: "demo-004", client: "City Clinic", industry: "Healthcare", proposal_text: "We will finish quickly.", result: "lost", weakness: "vague_timeline", reason: "No dated milestones were included.", reason_source: "ai_guess" },
  { id: "demo-005", client: "Metro Foods", industry: "Food and beverage", proposal_text: "We will hand over the website after launch.", result: "lost", weakness: "no_support_plan", reason: "The proposal did not describe post-launch help.", reason_source: "ai_guess" },
];

const weaknessInfo = {
  no_security: { name: "No security details", explanation: "The deal record flags security as an area that was not explained clearly.", fix: "Describe relevant security measures, data access, and backups." },
  vague_timeline: { name: "Vague timeline", explanation: "The deal record points to missing dates or delivery milestones.", fix: "Add dated milestones for design, review, testing, and launch." },
  unclear_pricing: { name: "Unclear pricing", explanation: "The deal record indicates the buyer could not evaluate the cost clearly.", fix: "State the total price, what it includes, and payment milestones." },
  no_support_plan: { name: "No support plan", explanation: "The deal record does not make post-launch support expectations clear.", fix: "Specify the support period, response times, and maintenance scope." },
  no_similar_work: { name: "No similar work", explanation: "The deal record suggests relevant examples were not included.", fix: "Add one or two comparable projects and their outcomes." },
  none: { name: "No weakness recorded", explanation: "This deal was saved without a specific proposal weakness.", fix: "Keep the strong parts of this proposal in mind." },
};

const sampleRules = {
  vague_timeline: { good: /\b\d+\s*(day|week)s?\b|\b(by|before)\s+\d{1,2}\s+[a-z]{3,}/i, bad: /[^.\n]*\b(soon|quickly|shortly|asap)\b[^.\n]*/i },
  unclear_pricing: { good: /(₹|\brs\.?|\binr)\s*\d/i, bad: /[^.\n]*\b(cost|price|pricing|charges)\b[^.\n]*/i },
  no_security: { good: /ssl|https|encrypt|backup/i, bad: /[^.\n]*\b(safe|secure|security)\b[^.\n]*/i },
  no_support_plan: { good: /\d+\s*(month|year)s?[^.\n]*(support|maintenance)|(support|maintenance)[^.\n]*\d+\s*(month|year)/i, bad: /[^.\n]*\b(support|maintenance)\b[^.\n]*/i },
  no_similar_work: { good: /we (have )?(built|delivered)|portfolio|case study/i, bad: /[^.\n]*\bany (kind|type)\b[^.\n]*/i },
};

const $ = selector => document.querySelector(selector);
const escapeHTML = value => String(value ?? "").replace(/[&<>"']/g, character => `&#${character.charCodeAt(0)};`);
const pretty = value => String(value || "").replaceAll("_", " ").replace(/\b\w/g, character => character.toUpperCase());
let mode = "connecting";
let deals = [];
let memoryLevel = 5;
let lastAnalysis = null;
let lastAnalysisWasDemo = false;

async function requestJSON(path, body) {
  const options = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const response = await fetch(`${API_BASE_URL}${path}`, options);
  if (!response.ok) throw new Error(`The server returned ${response.status}.`);
  try {
    return await response.json();
  } catch {
    throw new Error("The server response was not valid JSON.");
  }
}

function setMode(nextMode) {
  mode = nextMode;
  const status = $("#connectionStatus");
  status.className = `connection ${nextMode}`;
  $("#connectionLabel").textContent = nextMode === "connected" ? "Backend connected" : nextMode === "sample" ? "Sample mode" : "Connecting";
  $("#sampleBanner").hidden = nextMode !== "sample";
}

function validateDeals(data) {
  if (!Array.isArray(data)) throw new Error("The deals response was not a list.");
  if (!data.every(item => item && typeof item === "object" && !Array.isArray(item))) {
    throw new Error("The deals response contains an invalid deal.");
  }
  return data;
}

function validateAnalysis(data) {
  const allowedRisks = ["low", "medium", "high"];
  if (!data || typeof data !== "object" || !allowedRisks.includes(String(data.risk).toLowerCase()) || !Array.isArray(data.warnings)) {
    throw new Error("The analysis response was missing a risk level or warnings list.");
  }
  if (!data.warnings.every(item => item && typeof item === "object" && !Array.isArray(item))) {
    throw new Error("The analysis response contains an invalid warning.");
  }
  return data;
}

async function connectToBackend() {
  setMode("connecting");
  $("#dealList").innerHTML = '<div class="loading-state"><span class="spinner"></span>Connecting to your deal history…</div>';
  try {
    const data = validateDeals(await requestJSON("/deals"));
    deals = data;
    setMode("connected");
    renderAll();
  } catch {
    deals = [...sampleDeals];
    setMode("sample");
    renderAll();
  }
}

function renderAll() {
  renderDeals();
  renderLessons();
  renderMemory();
}

function renderMemory() {
  const included = memoryLevel === 0 ? [] : deals.slice(-memoryLevel);
  $("#memoryCount").textContent = String(included.length);
  $("#memoryUnit").textContent = `of ${memoryLevel} selected deals`;
  $("#memoryCaption").textContent = mode === "sample"
    ? "Local demo timeline only. No Hindsight retrieval is connected."
    : "Local timeline preview only. The backend applies memory retrieval during analysis.";
  $("#memoryRailFill").style.width = `${memoryLevel === 0 ? 0 : memoryLevel === 5 ? 33.333 : 100}%`;
  $("#draftMemoryValue").textContent = `${memoryLevel} ${memoryLevel === 1 ? "deal" : "deals"}`;
  $("#memoryIncluded").innerHTML = memoryLevel === 0
    ? '<span class="memory-empty">No deals included at level 0.</span>'
    : included.length
      ? `<span>Included in the local preview:</span>${included.map(deal => `<span class="memory-deal-chip"><strong>${escapeHTML(deal.client || "Unnamed client")}</strong><small>${escapeHTML(pretty(deal.result || "unknown"))}</small></span>`).join("")}`
      : '<span class="memory-empty">No saved deals are available for this selection yet.</span>';
  document.querySelectorAll(".memory-choice").forEach(button => {
    const selected = Number(button.dataset.level) === memoryLevel;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
  renderTimeline(included);
}

function renderTimeline(included) {
  $("#timelineCount").textContent = String(included.length);
  $("#timelineSelection").textContent = `${memoryLevel} ${memoryLevel === 1 ? "deal" : "deals"} selected`;
  if (!included.length) {
    $("#timelineList").innerHTML = `<div class="empty-state"><span class="empty-icon" aria-hidden="true">◎</span><h3>${memoryLevel === 0 ? "No deals selected" : "No deals available in this view"}</h3><p>${memoryLevel === 0 ? "Choose 5 or 20 deals to preview saved deal memories." : "Add past deals to build your local memory timeline."}</p></div>`;
    return;
  }
  $("#timelineList").innerHTML = included.map((deal, index) => {
    const result = String(deal.result || "unknown").toLowerCase();
    const source = deal.reason_source === "client_said" ? "Client reported" : deal.reason_source === "ai_guess" ? "AI guess" : "Source not provided";
    return `<article class="timeline-item">
      <div class="timeline-marker"><span>${String(index + 1).padStart(2, "0")}</span></div>
      <div class="timeline-record">
        <div class="timeline-record-head"><div><span class="timeline-id">${escapeHTML(deal.id || "Deal ID unavailable")}</span><h3>${escapeHTML(deal.client || "Unnamed client")}</h3></div><span class="badge ${escapeHTML(result)}">${escapeHTML(pretty(result))}</span></div>
        <div class="timeline-details"><span><small>WEAKNESS</small>${escapeHTML(weaknessInfo[deal.weakness]?.name || pretty(deal.weakness || "Not provided"))}</span><span><small>REASON SOURCE</small>${escapeHTML(source)}</span></div>
        ${deal.reason ? `<p class="timeline-reason">${escapeHTML(deal.reason)}</p>` : ""}
      </div>
    </article>`;
  }).join("");
}

function renderDeals() {
  const total = deals.length;
  const won = deals.filter(deal => String(deal.result).toLowerCase() === "won").length;
  const lost = deals.filter(deal => String(deal.result).toLowerCase() === "lost").length;
  $("#dealCount").textContent = String(total);
  $("#totalDeals").textContent = String(total);
  $("#wonDeals").textContent = String(won);
  $("#lostDeals").textContent = String(lost);
  $("#listTotal").textContent = `${total} ${total === 1 ? "record" : "records"}`;
  if (!total) {
    $("#dealList").innerHTML = '<div class="empty-state"><span class="empty-icon" aria-hidden="true">＋</span><h3>No deals in your history yet</h3><p>Add a past proposal and its outcome. DealScar will use these memories to make future reviews more specific.</p></div>';
    return;
  }
  $("#dealList").innerHTML = [...deals].reverse().map(deal => {
    const result = String(deal.result || "unknown").toLowerCase();
    const source = deal.reason_source === "client_said" ? "Client reported" : deal.reason_source === "ai_guess" ? "Team guess" : "Source not provided";
    return `<article class="deal-card">
      <div class="deal-card-top"><h3>${escapeHTML(deal.client || "Unnamed client")}</h3><span class="badge ${escapeHTML(result)}">${escapeHTML(pretty(result))}</span></div>
      <p class="deal-meta">${escapeHTML(deal.industry || "Industry not provided")}${deal.id ? ` · ${escapeHTML(deal.id)}` : ""}</p>
      <p class="deal-excerpt">“${escapeHTML(deal.proposal_text || "No proposal excerpt provided.")}”</p>
      <div class="deal-tags"><span class="badge neutral">${escapeHTML(weaknessInfo[deal.weakness]?.name || pretty(deal.weakness || "weakness not provided"))}</span><span class="source-tag ${deal.reason_source === "client_said" ? "client-said" : "ai-guess"}">${escapeHTML(source)}</span></div>
      ${deal.reason ? `<p class="deal-reason">${escapeHTML(deal.reason)}</p>` : ""}
    </article>`;
  }).join("");
}

function renderLessons() {
  const byWeakness = new Map();
  for (const deal of deals) {
    if (!deal.weakness || deal.weakness === "none") continue;
    if (!byWeakness.has(deal.weakness)) byWeakness.set(deal.weakness, []);
    byWeakness.get(deal.weakness).push(deal);
  }
  const analysisWarnings = !lastAnalysisWasDemo && lastAnalysis ? lastAnalysis.warnings : [];
  const lessons = [...byWeakness.entries()].map(([weakness, supportingDeals]) => {
    const info = weaknessInfo[weakness] || { name: pretty(weakness), explanation: "This weakness was recorded in a saved deal.", fix: "Review the deal notes and make the relevant proposal detail explicit." };
    const warning = analysisWarnings.find(item => item.weakness === weakness);
    const support = supportingDeals.find(item => item.result === "lost") || supportingDeals[0];
    return { weakness, info, supportingDeals, support, warning };
  });
  $("#lessonCount").textContent = String(lessons.length);
  if (!lessons.length) {
    $("#lessonList").innerHTML = `<div class="empty-state"><span class="empty-icon" aria-hidden="true">✳</span><h3>${mode === "sample" ? "No sample lessons available" : "No lessons to show yet"}</h3><p>${mode === "sample" ? "Try reconnecting to load the demo deals, or add a deal above." : "Save deals with an identified weakness to start building a useful lesson history."}</p></div>`;
    return;
  }
  $("#lessonList").innerHTML = lessons.map(({ weakness, info, supportingDeals, support, warning }) => {
    const sourceText = [...new Set(supportingDeals.map(item => item.reason_source === "client_said" ? "Client-reported" : item.reason_source === "ai_guess" ? "Team guess" : "Source not provided"))].join(" · ");
    const trust = warning && ["weak", "medium", "strong"].includes(String(warning.trust).toLowerCase())
      ? `<span class="badge ${escapeHTML(String(warning.trust).toLowerCase())}">${escapeHTML(pretty(warning.trust))} trust · latest analysis</span>` : "";
    const fix = warning && warning.fix ? warning.fix : info.fix;
    return `<article class="lesson-card">
      <div class="lesson-top"><h2>${escapeHTML(info.name)}</h2>${trust}</div>
      <p class="lesson-description">${escapeHTML(info.explanation)}</p>
      <div class="lesson-detail-grid">
        <div class="lesson-detail"><span class="quote-label">WHAT THE DEAL RECORD SAYS</span><p>${escapeHTML(support?.reason || "No reason was recorded for this deal.")}</p></div>
        <div class="lesson-detail"><span class="quote-label">SUGGESTED CORRECTION</span><p>${escapeHTML(fix)}</p></div>
      </div>
      <div class="lesson-foot"><span class="badge ${support?.result === "lost" ? "lost" : support?.result === "won" ? "won" : "neutral"}">${escapeHTML(support?.client || "Saved deal")}${support?.result ? ` · ${escapeHTML(pretty(support.result))}` : ""}</span><span class="lesson-source">Reason source: ${escapeHTML(sourceText)}</span>${support?.id ? `<span class="lesson-source">ID ${escapeHTML(support.id)}</span>` : ""}</div>
    </article>`;
  }).join("");
}

function showScreen(screenName) {
  document.querySelectorAll(".screen").forEach(screen => { screen.hidden = screen.id !== `screen-${screenName}`; });
  document.querySelectorAll(".nav-item").forEach(button => {
    const active = button.dataset.screen === screenName;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  const titles = { past: "Past deals", check: "Check my draft", lessons: "Lessons", memory: "Memory timeline" };
  $("#screenTitle").textContent = titles[screenName] || "Workspace";
}

function sampleCheck(draft, level) {
  const memory = level === 0 ? [] : deals.slice(-level);
  const warnings = [];
  for (const [weakness, rule] of Object.entries(sampleRules)) {
    if (rule.good.test(draft)) continue;
    const match = draft.match(rule.bad);
    const old = memory.find(item => item.weakness === weakness && item.result === "lost");
    if (!match && !old) continue;
    warnings.push({
      weakness,
      fix: weaknessInfo[weakness].fix,
      draft_line: match ? match[0].trim() : "Missing",
      past_line: old ? old.proposal_text : null,
      past_deal_id: old ? old.id : null,
      past_deal: old ? `${old.client}, lost` : null,
      trust: null,
    });
  }
  const risk = warnings.length >= 3 ? "high" : warnings.length ? "medium" : "low";
  return { risk, warnings };
}

function renderWarning(warning) {
  const weakness = weaknessInfo[warning.weakness]?.name || pretty(warning.weakness || "Proposal risk");
  const isMissing = String(warning.draft_line).toLowerCase() === "missing";
  const hasEvidence = warning.past_line != null && warning.past_deal_id != null && warning.past_deal != null;
  const trustValue = String(warning.trust || "").toLowerCase();
  const trust = ["weak", "medium", "strong"].includes(trustValue)
    ? `<div class="trust-line">Backend trust <span class="badge ${escapeHTML(trustValue)}">${escapeHTML(pretty(trustValue))}</span></div>` : "";
  const leftClass = isMissing ? "quote-box quote-missing" : "quote-box";
  const leftContent = isMissing ? "This section is missing from your draft." : warning.draft_line || "No draft line provided.";
  let evidence;
  if (hasEvidence) {
    evidence = `<div class="quote-box past"><span class="quote-label">LESSON FROM A PAST DEAL</span>${escapeHTML(warning.past_line)}<div class="evidence-meta">${escapeHTML(warning.past_deal)} · ${escapeHTML(warning.past_deal_id)}</div></div>`;
  } else {
    evidence = '<div class="quote-box quote-no-memory"><span class="quote-label">LESSON FROM A PAST DEAL</span>No previous deal memory used.</div>';
  }
  return `<article class="warning-card">
    <div class="warning-heading"><h3>${escapeHTML(weakness)}</h3><span class="badge neutral">${escapeHTML(pretty(warning.weakness || "review"))}</span></div>
    <div class="compare"><div class="${leftClass}"><span class="quote-label">YOUR CURRENT DRAFT</span>${escapeHTML(leftContent)}</div>${evidence}</div>
    ${warning.fix ? `<div class="suggestion"><strong>Suggested fix</strong><span>${escapeHTML(warning.fix)}</span></div>` : ""}
    ${trust}
    ${lastAnalysisWasDemo ? '<p class="warning-note"><strong>DEMO DATA</strong> · Illustrative sample analysis, not Hindsight results.</p>' : ""}
  </article>`;
}

function renderAnalysis(data, demo) {
  lastAnalysis = data;
  lastAnalysisWasDemo = demo;
  const risk = String(data.risk).toLowerCase();
  const warnings = data.warnings;
  $("#resultsPlaceholder").hidden = true;
  $("#results").innerHTML = `<div class="risk-summary">
    <div class="risk-summary-copy"><span class="risk-symbol ${escapeHTML(risk)}">${risk === "low" ? "✓" : risk === "medium" ? "!" : "×"}</span><span><strong>Overall risk: ${escapeHTML(pretty(risk))}</strong><small>${warnings.length} ${warnings.length === 1 ? "item" : "items"} flagged for review</small></span></div>
    ${demo ? '<span class="demo-analysis-tag">DEMO DATA</span>' : `<span class="badge ${escapeHTML(risk)}">${escapeHTML(pretty(risk))}</span>`}
  </div>${warnings.length ? warnings.map(renderWarning).join("") : '<div class="results-empty"><strong>No warnings found</strong>No risks were returned for this draft at the selected memory level.</div>'}`;
  renderLessons();
}

document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => showScreen(button.dataset.screen)));
document.querySelectorAll(".memory-choice").forEach(button => button.addEventListener("click", () => {
  memoryLevel = Number(button.dataset.level);
  renderMemory();
}));
$("#retryConnection").addEventListener("click", connectToBackend);

$("#dealForm").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;
  const button = $("#saveDealButton");
  const message = $("#saveMessage");
  const newDeal = Object.fromEntries(new FormData(form));
  button.disabled = true;
  message.className = "form-message";
  message.textContent = mode === "sample" ? "Adding sample deal…" : "Saving deal…";
  try {
    if (mode === "sample") {
      newDeal.id = `demo-${String(deals.length + 1).padStart(3, "0")}`;
      deals = [...deals, newDeal];
      message.className = "form-message success";
      message.textContent = "Added to local sample data. It is not saved to Hindsight.";
    } else {
      const saved = await requestJSON("/add-deal", newDeal);
      if (saved && typeof saved === "object" && !Array.isArray(saved) && saved.client) {
        deals = [...deals.filter(item => !saved.id || item.id !== saved.id), saved];
      } else {
        deals = validateDeals(await requestJSON("/deals"));
      }
      message.className = "form-message success";
      message.textContent = "Deal saved to the backend.";
    }
    form.reset();
    renderAll();
  } catch (error) {
    message.className = "form-message error";
    message.textContent = `Could not save this deal. ${error.message}`;
  } finally {
    button.disabled = false;
  }
});

$("#draftForm").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;
  const button = $("#analyzeButton");
  const results = $("#results");
  const isDemo = mode === "sample";
  button.disabled = true;
  $("#resultsPlaceholder").hidden = true;
  results.innerHTML = '<div class="results-loading"><span class="spinner"></span>&nbsp; Reviewing your draft…</div>';
  const payload = {
    client: $("#draftClient").value.trim(),
    draft_text: $("#draftText").value.trim(),
    memory_level: memoryLevel,
  };
  try {
    const response = isDemo ? sampleCheck(payload.draft_text, memoryLevel) : await requestJSON("/check-draft", payload);
    renderAnalysis(validateAnalysis(response), isDemo);
  } catch (error) {
    results.innerHTML = `<div class="results-error"><strong>We couldn’t analyse this draft.</strong><br />${escapeHTML(error.message)} ${isDemo ? "Please try again." : "Check that the backend is running, then retry."}</div>`;
  } finally {
    button.disabled = false;
  }
});

showScreen("past");
renderMemory();
connectToBackend();