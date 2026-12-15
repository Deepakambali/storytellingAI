/* StoryWeave Frontend Application */

const state = {
  presets: null,
  stories: [],
  activeStory: null,
  isGenerating: false,
  settings: loadSettings(),
};

function loadSettings() {
  try {
    const saved = localStorage.getItem("storyweave_ai_settings");
    if (saved) return JSON.parse(saved);
  } catch (_) {}
  return {
    provider: "auto",
    gemini_api_key: "",
    gemini_model: "gemini-2.5-flash",
    openai_base_url: "https://api.openai.com/v1",
    openai_api_key: "",
    openai_model: "gpt-4o-mini",
  };
}

function saveSettingsToStorage() {
  localStorage.setItem("storyweave_ai_settings", JSON.stringify(state.settings));
}

function getRuntimePayload() {
  return {
    provider: state.settings.provider || "auto",
    runtime_config: {
      gemini_api_key: state.settings.gemini_api_key,
      gemini_model: state.settings.gemini_model,
      openai_base_url: state.settings.openai_base_url,
      openai_api_key: state.settings.openai_api_key,
      openai_model: state.settings.openai_model,
    },
  };
}

// DOM Helpers
const $ = (id) => document.getElementById(id);

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

async function apiFetch(url, options = {}) {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || `Request failed (${resp.status})`);
  }
  return data;
}

// Initialization
async function init() {
  bindEvents();
  updateProviderBadge();
  await Promise.all([loadPresets(), refreshStories()]);
}

function bindEvents() {
  $("newStoryBtn").addEventListener("click", showLauncher);

  $("newStoryForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await handleStartStory();
  });

  $("customDecisionForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const val = $("customDecisionInput").value.trim();
    if (!val || state.isGenerating) return;
    $("customDecisionInput").value = "";
    await handleAdvanceStory({ decision_text: val });
  });

  $("exportStoryBtn").addEventListener("click", () => {
    if (!state.activeStory) return;
    window.location.href = `/api/stories/${encodeURIComponent(state.activeStory.id)}/export`;
  });

  $("deleteStoryBtn").addEventListener("click", handleDeleteActiveStory);

  // Memory Tabs
  document.querySelectorAll(".mem-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".mem-tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".mem-tab-pane").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const tab = btn.dataset.tab;
      const paneId = tab === "characters" ? "tabCharacters" : tab === "events" ? "tabEvents" : "tabSummary";
      $(paneId).classList.add("active");
    });
  });

  // Mobile memory drawer
  $("mobileMemoryToggle").addEventListener("click", () => {
    $("memoryPanel").classList.toggle("open");
  });
  $("closeMemoryBtn").addEventListener("click", () => {
    $("memoryPanel").classList.remove("open");
  });

  // Settings Modal
  $("openSettingsBtn").addEventListener("click", openSettingsModal);
  $("closeSettingsBtn").addEventListener("click", () => $("settingsModal").classList.add("hidden"));
  $("providerSelect").addEventListener("change", syncModalProviderFields);
  $("saveSettingsBtn").addEventListener("click", handleSaveSettings);
  $("testConnectionBtn").addEventListener("click", handleTestConnection);
}

async function loadPresets() {
  const data = await apiFetch("/api/presets");
  state.presets = data;

  populateSelect($("genreSelect"), data.genres);
  populateSelect($("languageSelect"), data.languages);
  populateSelect($("toneSelect"), data.tones);

  const grid = $("presetsGrid");
  grid.innerHTML = "";
  data.presets.forEach((p) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "preset-card";
    card.innerHTML = `
      <div class="preset-genre">${escapeHtml(p.genre)} · ${escapeHtml(p.language)}</div>
      <div class="preset-title">${escapeHtml(p.title)}</div>
      <p class="preset-desc">${escapeHtml(p.theme)}</p>
    `;
    card.addEventListener("click", () => {
      $("themeInput").value = p.theme;
      $("genreSelect").value = p.genre;
      $("languageSelect").value = p.language;
      $("toneSelect").value = p.tone;
      $("protagonistInput").value = p.protagonist;
      $("themeInput").focus();
    });
    grid.appendChild(card);
  });
}

function populateSelect(selectEl, items) {
  selectEl.innerHTML = "";
  items.forEach((item) => {
    const opt = document.createElement("option");
    opt.value = item;
    opt.textContent = item;
    selectEl.appendChild(opt);
  });
}

async function refreshStories() {
  const data = await apiFetch("/api/stories");
  state.stories = data.stories || [];
  renderStoryList();
}

function renderStoryList() {
  const listEl = $("storyList");
  if (!state.stories.length) {
    listEl.innerHTML = `<p class="empty-hint">No stories yet. Launch your first Indian saga.</p>`;
    return;
  }

  listEl.innerHTML = "";
  state.stories.forEach((s) => {
    const div = document.createElement("div");
    div.className = `story-item ${state.activeStory && state.activeStory.id === s.id ? "active" : ""}`;
    div.innerHTML = `
      <div class="story-item-title">${escapeHtml(s.title)}</div>
      <div class="story-item-meta">
        <span>Ch.${s.chapter_count} · ${s.character_count} chars</span>
        <span>${escapeHtml(s.language)}</span>
      </div>
    `;
    div.addEventListener("click", () => loadStory(s.id));
    listEl.appendChild(div);
  });
}

function showLauncher() {
  state.activeStory = null;
  $("launcherView").classList.remove("hidden");
  $("storyView").classList.add("hidden");
  $("memoryEmptyState").classList.remove("hidden");
  $("memoryActiveState").classList.add("hidden");
  renderStoryList();
}

async function loadStory(storyId) {
  const data = await apiFetch(`/api/stories/${encodeURIComponent(storyId)}`);
  state.activeStory = data.story;
  renderActiveStory(null);
  await refreshStories();
}

async function handleStartStory() {
  const theme = $("themeInput").value.trim();
  if (!theme || state.isGenerating) return;

  const btn = $("startStoryBtn");
  btn.disabled = true;
  btn.textContent = "Weaving Chapter 1...";
  state.isGenerating = true;

  try {
    const runtime = getRuntimePayload();
    const res = await apiFetch("/api/stories", {
      method: "POST",
      body: JSON.stringify({
        theme,
        genre: $("genreSelect").value,
        language: $("languageSelect").value,
        tone: $("toneSelect").value,
        protagonist_name: $("protagonistInput").value.trim() || "Aarav",
        provider: runtime.provider,
        runtime_config: runtime.runtime_config,
      }),
    });
    state.activeStory = res.story;
    renderActiveStory(res.warning);
    await refreshStories();
  } catch (err) {
    alert(`Could not start story: ${err.message}`);
  } finally {
    state.isGenerating = false;
    btn.disabled = false;
    btn.textContent = "Begin Interactive Story →";
  }
}

async function handleAdvanceStory({ choice_id = null, decision_text = null }) {
  if (!state.activeStory || state.isGenerating) return;
  state.isGenerating = true;
  setDecisionBusy(true);

  try {
    const runtime = getRuntimePayload();
    const res = await apiFetch(`/api/stories/${encodeURIComponent(state.activeStory.id)}/step`, {
      method: "POST",
      body: JSON.stringify({
        choice_id,
        decision_text,
        provider: runtime.provider,
        runtime_config: runtime.runtime_config,
      }),
    });
    state.activeStory = res.story;
    renderActiveStory(res.warning);
    await refreshStories();
    // Scroll latest chapter into view
    const chapters = document.querySelectorAll(".chapter-card");
    if (chapters.length) {
      chapters[chapters.length - 1].scrollIntoView({ behavior: "smooth", block: "start" });
    }
  } catch (err) {
    alert(`Could not advance story: ${err.message}`);
  } finally {
    state.isGenerating = false;
    setDecisionBusy(false);
  }
}

function setDecisionBusy(busy) {
  $("generatingIndicator").classList.toggle("hidden", !busy);
  $("customDecisionBtn").disabled = busy;
  $("customDecisionInput").disabled = busy;
  document.querySelectorAll(".choice-btn").forEach((b) => {
    b.disabled = busy;
  });
}

async function handleDeleteActiveStory() {
  if (!state.activeStory) return;
  const ok = confirm(`Delete "${state.activeStory.title}" permanently?`);
  if (!ok) return;

  await apiFetch(`/api/stories/${encodeURIComponent(state.activeStory.id)}`, {
    method: "DELETE",
  });
  showLauncher();
  await refreshStories();
}

function renderActiveStory(warningText) {
  const story = state.activeStory;
  if (!story) return;

  $("launcherView").classList.add("hidden");
  $("storyView").classList.remove("hidden");

  $("storyTitleHeading").textContent = story.title;
  $("storyThemeSub").textContent = `Theme: ${story.theme} · Protagonist: ${story.protagonist_name}`;
  $("storyGenreBadge").textContent = story.genre;
  $("storyLangBadge").textContent = `${story.language} · ${story.tone}`;
  $("storyProviderBadge").textContent = `Engine: ${story.provider}`;

  if (warningText) {
    $("warningBanner").textContent = warningText;
    $("warningBanner").classList.remove("hidden");
  } else {
    $("warningBanner").classList.add("hidden");
  }

  renderChapters(story.segments || []);
  renderChoices(story);
  renderMemoryPanel(story);
}

function renderChapters(segments) {
  const container = $("chaptersContainer");
  container.innerHTML = "";

  segments.forEach((seg) => {
    const card = document.createElement("article");
    card.className = "chapter-card";

    const paragraphs = (seg.narrative_text || "")
      .split(/\n\s*\n/)
      .filter((p) => p.trim())
      .map((p) => `<p>${escapeHtml(p.trim())}</p>`)
      .join("");

    const decisionHtml =
      seg.chapter_num > 1 && seg.user_decision
        ? `<div class="decision-echo"><strong>Your Decision:</strong> ${escapeHtml(seg.user_decision)}</div>`
        : "";

    const recalledChars = (seg.recalled_characters || [])
      .map((c) => `<span class="recall-pill">👤 Recalled: ${escapeHtml(c)}</span>`)
      .join("");
    const recalledEvents = (seg.recalled_events || [])
      .map((ev) => `<span class="recall-pill recall-pill-event">🔗 Callback: ${escapeHtml(ev)}</span>`)
      .join("");

    const callbackHtml =
      recalledChars || recalledEvents || seg.prompt_context_preview
        ? `
        <div class="callback-strip">
          ${recalledChars || recalledEvents ? `<div class="callback-pills">${recalledChars}${recalledEvents}</div>` : ""}
          ${
            seg.prompt_context_preview
              ? `<details class="prompt-details">
                  <summary>Inspect Memory Context Injected for Chapter ${seg.chapter_num}</summary>
                  <pre>${escapeHtml(seg.prompt_context_preview)}</pre>
                </details>`
              : ""
          }
        </div>`
        : "";

    card.innerHTML = `
      <div class="chapter-top">
        <div>
          <span class="chapter-kicker">Chapter ${seg.chapter_num}</span>
          <h2 class="chapter-title">${escapeHtml(seg.scene_title)}</h2>
        </div>
        <span class="chapter-location">📍 ${escapeHtml(seg.location)}</span>
      </div>
      ${decisionHtml}
      <div class="chapter-prose">${paragraphs}</div>
      ${callbackHtml}
    `;
    container.appendChild(card);
  });
}

function renderChoices(story) {
  $("decisionProtagonist").textContent = story.protagonist_name || "you";
  const grid = $("choicesGrid");
  grid.innerHTML = "";

  (story.pending_choices || []).forEach((choice) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "choice-btn";
    btn.innerHTML = `
      <span class="choice-approach">${escapeHtml(choice.approach || "Choice")}</span>
      <span class="choice-label">${escapeHtml(choice.label)}</span>
      ${choice.consequence_hint ? `<span class="choice-hint">${escapeHtml(choice.consequence_hint)}</span>` : ""}
    `;
    btn.addEventListener("click", () => handleAdvanceStory({ choice_id: choice.id }));
    grid.appendChild(btn);
  });
}

function renderMemoryPanel(story) {
  $("memoryEmptyState").classList.add("hidden");
  $("memoryActiveState").classList.remove("hidden");

  const ws = story.world_state || {};
  $("memLocation").textContent = ws.location || "Unknown";
  $("memTime").textContent = ws.time_of_day || "Dusk";

  const dharma = Number(ws.dharma ?? 50);
  const tension = Number(ws.tension ?? 30);
  $("memDharmaVal").textContent = `${dharma}/100`;
  $("memDharmaBar").style.width = `${dharma}%`;
  $("memTensionVal").textContent = `${tension}/100`;
  $("memTensionBar").style.width = `${tension}%`;

  const invEl = $("memInventory");
  const items = ws.inventory || [];
  invEl.innerHTML = items.length
    ? items.map((i) => `<span class="inv-chip">🗝 ${escapeHtml(i)}</span>`).join("")
    : `<span class="empty-hint">No clues collected yet.</span>`;

  // Characters tab
  const chars = story.characters || [];
  $("charCount").textContent = String(chars.length);
  const charPane = $("tabCharacters");
  charPane.innerHTML = chars.length
    ? chars
        .map((c) => {
          const traits = (c.traits || [])
            .map((t) => `<span class="trait-tag">${escapeHtml(t)}</span>`)
            .join("");
          return `
            <div class="char-card">
              <div class="char-head">
                <div>
                  <div class="char-name">${escapeHtml(c.name)}</div>
                  <div class="char-role">${escapeHtml(c.role)} · ${escapeHtml(c.archetype)}</div>
                </div>
                <span class="char-status">${escapeHtml(c.status)}</span>
              </div>
              <div class="meter-block" style="margin-top:8px;">
                <div class="meter-label-row">
                  <span>${escapeHtml(c.relationship)}</span>
                  <span>Trust ${c.trust_score}/100</span>
                </div>
                <div class="meter-track">
                  <div class="meter-fill meter-dharma" style="width:${c.trust_score}%"></div>
                </div>
              </div>
              ${traits ? `<div class="char-traits">${traits}</div>` : ""}
              <div class="char-notes">Last seen: ${escapeHtml(c.last_seen_location || "—")} (Ch.${c.last_chapter})</div>
              ${c.notes ? `<p class="char-notes">${escapeHtml(c.notes)}</p>` : ""}
            </div>
          `;
        })
        .join("")
    : `<p class="empty-hint">No characters introduced yet.</p>`;

  // Events tab
  const events = story.events || [];
  $("eventCount").textContent = String(events.length);
  const evPane = $("tabEvents");
  evPane.innerHTML = events.length
    ? [...events]
        .reverse()
        .map(
          (ev) => `
          <div class="event-card">
            <div class="event-head">
              <span>Ch.${ev.chapter_num} · ${escapeHtml(ev.event_type.toUpperCase())}</span>
              <span class="${ev.is_resolved ? "event-resolved" : "event-open"}">
                ${ev.is_resolved ? "✓ Resolved" : "● Open Thread"}
              </span>
            </div>
            <div>${escapeHtml(ev.summary)}</div>
          </div>
        `
        )
        .join("")
    : `<p class="empty-hint">No events recorded yet.</p>`;

  // Saga Summary tab
  $("tabSummary").innerHTML = `
    <div class="summary-card">
      <strong>Running Saga Memory</strong>
      <p style="margin:8px 0 0; line-height:1.5; color:var(--ink-muted);">
        ${escapeHtml(story.memory_summary || "Your saga is just beginning.")}
      </p>
    </div>
  `;
}

// Settings Modal Logic
function openSettingsModal() {
  $("providerSelect").value = state.settings.provider || "auto";
  $("geminiKeyInput").value = state.settings.gemini_api_key || "";
  $("geminiModelInput").value = state.settings.gemini_model || "gemini-2.5-flash";
  $("openaiBaseInput").value = state.settings.openai_base_url || "https://api.openai.com/v1";
  $("openaiKeyInput").value = state.settings.openai_api_key || "";
  $("openaiModelInput").value = state.settings.openai_model || "gpt-4o-mini";
  $("testConnectionResult").classList.add("hidden");
  syncModalProviderFields();
  $("settingsModal").classList.remove("hidden");
}

function syncModalProviderFields() {
  const p = $("providerSelect").value;
  $("geminiFields").classList.toggle("hidden", p === "builtin" || p === "openai");
  $("openaiFields").classList.toggle("hidden", p === "builtin" || p === "gemini");
}

function readModalSettings() {
  return {
    provider: $("providerSelect").value,
    gemini_api_key: $("geminiKeyInput").value.trim(),
    gemini_model: $("geminiModelInput").value.trim() || "gemini-2.5-flash",
    openai_base_url: $("openaiBaseInput").value.trim() || "https://api.openai.com/v1",
    openai_api_key: $("openaiKeyInput").value.trim(),
    openai_model: $("openaiModelInput").value.trim() || "gpt-4o-mini",
  };
}

function handleSaveSettings() {
  state.settings = readModalSettings();
  saveSettingsToStorage();
  updateProviderBadge();
  $("settingsModal").classList.add("hidden");
}

async function handleTestConnection() {
  const draft = readModalSettings();
  const resBox = $("testConnectionResult");
  resBox.className = "test-result";
  resBox.textContent = "Testing connection...";
  resBox.classList.remove("hidden");

  try {
    const provToTest = draft.provider === "auto"
      ? (draft.gemini_api_key ? "gemini" : draft.openai_api_key ? "openai" : "builtin")
      : draft.provider;
    const data = await apiFetch("/api/config/test", {
      method: "POST",
      body: JSON.stringify({
        provider: provToTest,
        runtime_config: draft,
      }),
    });
    resBox.classList.add(data.ok ? "ok" : "err");
    resBox.textContent = data.message;
  } catch (err) {
    resBox.classList.add("err");
    resBox.textContent = err.message;
  }
}

function updateProviderBadge() {
  const p = state.settings.provider || "auto";
  const label =
    p === "builtin"
      ? "Built-in Engine"
      : p === "gemini"
      ? "Gemini API"
      : p === "openai"
      ? "OpenAI / Ollama"
      : state.settings.gemini_api_key
      ? "Auto (Gemini)"
      : state.settings.openai_api_key
      ? "Auto (OpenAI)"
      : "Auto (Built-in)";
  $("providerStatusBadge").textContent = `Engine: ${label}`;
}

document.addEventListener("DOMContentLoaded", init);
