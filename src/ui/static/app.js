(() => {
  "use strict";

  const FALLBACK_API_BASE = "http://127.0.0.1:8000";
  const REQUEST_TIMEOUT_MS = 90000;
  const HEALTH_TIMEOUT_MS = 10000;
  const META_TIMEOUT_MS = 15000;
  const ANY_CUISINE = "(any)";
  const DEFAULT_HINTS = [
    "Lower the minimum rating.",
    "Choose “(any)” for cuisine.",
    "Try a different budget.",
  ];

  const $ = (id) => document.getElementById(id);

  const els = {
    status: $("api-status"),
    statusText: $("api-status-text"),
    form: $("preferences-form"),
    results: $("results"),
    dropdownNote: $("dropdown-note"),
    location: $("location"),
    locationField: $("location-field"),
    locationError: $("location-error"),
    locationChevron: $("location-chevron"),
    locationList: $("location-list"),
    cuisine: $("cuisine"),
    cuisineField: $("cuisine-field"),
    cuisineChevron: $("cuisine-chevron"),
    cuisineList: $("cuisine-list"),
    minRating: $("min-rating"),
    minRatingValue: $("min-rating-value"),
    additional: $("additional"),
    submit: $("submit-button"),
    submitLabel: $("submit-label"),
    submitSpinner: $("submit-spinner"),
    useLlm: $("use-llm"),
    numResults: $("num-results"),
    numResultsValue: $("num-results-value"),
    apiBase: $("api-base"),
    advanced: $("advanced"),
  };

  const state = {
    apiBase: initialApiBase(),
    health: "checking", // checking | ok | degraded | unavailable
    storeRows: null,
    locations: [],
    cuisines: [],
    dropdownsUnavailable: false,
    budget: "medium",
    loading: false,
    view: "initial", // initial | loading | results | empty | connection | failure
    lastResponse: null,
    lastPayload: null,
    failureDetail: "",
    failureKind: "connection",
    requestId: 0,
  };

  function initialApiBase() {
    const configured = window.__API_BASE_URL__;
    if (typeof configured === "string" && configured.trim()) {
      return configured.trim().replace(/\/+$/, "");
    }
    const params = new URLSearchParams(window.location.search);
    const fromQuery = params.get("api_base");
    if (fromQuery) return fromQuery.replace(/\/+$/, "");

    if (window.location.protocol === "http:" || window.location.protocol === "https:") {
      const port = window.location.port;
      // The Streamlit host on 8501 does not serve the API.
      if (port !== "8501") return window.location.origin;
    }
    return FALLBACK_API_BASE;
  }

  function apiBase() {
    return (els.apiBase.value || state.apiBase || FALLBACK_API_BASE).trim().replace(/\/+$/, "");
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function icon(name, className = "", style = "") {
    const cls = className ? ` class="material-symbols-outlined ${className}"` : ' class="material-symbols-outlined"';
    const st = style ? ` style="${style}"` : "";
    return `<span${cls}${st} aria-hidden="true">${name}</span>`;
  }

  function safeUrl(value) {
    if (!value || typeof value !== "string") return null;
    try {
      const url = new URL(value);
      if (url.protocol === "http:" || url.protocol === "https:") return url.href;
    } catch (_err) {
      return null;
    }
    return null;
  }

  function formatCost(cost) {
    if (cost === null || cost === undefined || cost === "" || Number.isNaN(Number(cost))) return "—";
    return `₹${Number(cost).toLocaleString("en-IN")} for two`;
  }

  function formatRating(rating) {
    if (rating === null || rating === undefined || rating === "" || Number.isNaN(Number(rating))) return "—";
    return Number(rating).toFixed(1);
  }

  function formatCount(value) {
    const n = Number(value);
    return Number.isFinite(n) ? n.toLocaleString("en-IN") : String(value);
  }

  async function fetchJson(path, options = {}, timeoutMs = REQUEST_TIMEOUT_MS) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(`${apiBase()}${path}`, { ...options, signal: controller.signal });
      let body = null;
      const text = await response.text();
      if (text) {
        try {
          body = JSON.parse(text);
        } catch (_err) {
          body = { detail: text };
        }
      }
      return { response, body };
    } finally {
      clearTimeout(timer);
    }
  }

  function detailText(body) {
    if (!body) return "";
    const detail = body.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          if (typeof item === "string") return item;
          const loc = Array.isArray(item.loc) ? item.loc.filter((p) => p !== "body").join(".") : "";
          return loc ? `${loc}: ${item.msg}` : item.msg;
        })
        .filter(Boolean)
        .join("; ");
    }
    return "";
  }

  /* ---------- Health and metadata ---------- */

  function renderStatus() {
    const pill = els.status;
    pill.classList.remove("status-ok", "status-error", "status-checking", "status-warning");
    if (state.health === "ok") {
      pill.classList.add("status-ok");
      const rows = state.storeRows == null ? "" : ` · ${formatCount(state.storeRows)} restaurants`;
      els.statusText.textContent = `API healthy${rows}`;
    } else if (state.health === "degraded") {
      pill.classList.add("status-warning");
      els.statusText.textContent = "API degraded · restaurant data unavailable";
    } else if (state.health === "unavailable") {
      pill.classList.add("status-error");
      els.statusText.textContent = "API unavailable";
    } else {
      pill.classList.add("status-checking");
      els.statusText.textContent = "Checking API…";
    }
  }

  function apiUsable() {
    return state.health === "ok";
  }

  async function checkHealth() {
    try {
      const { response, body } = await fetchJson("/health", {}, HEALTH_TIMEOUT_MS);
      if (!response.ok || !body) throw new Error("Health check failed");
      if (body.status === "ok" && body.store_loaded) {
        state.health = "ok";
        state.storeRows = body.store_rows;
      } else {
        state.health = "degraded";
        state.storeRows = null;
        state.failureDetail = body.detail || "";
      }
    } catch (_err) {
      state.health = "unavailable";
      state.storeRows = null;
    }
    renderStatus();
    updateSubmitState();

    if (!apiUsable()) {
      if (state.view !== "loading") {
        state.view = "connection";
        state.failureKind = "connection";
        renderResults();
      }
      return false;
    }

    if (state.view === "connection") {
      state.view = state.lastResponse ? (hasResults(state.lastResponse) ? "results" : "empty") : "initial";
      renderResults();
    }
    return true;
  }

  async function loadMeta() {
    if (!apiUsable()) return;
    const results = await Promise.allSettled([
      fetchJson("/meta/locations", {}, META_TIMEOUT_MS),
      fetchJson("/meta/cuisines", {}, META_TIMEOUT_MS),
    ]);

    const read = (result) => {
      if (result.status !== "fulfilled") return null;
      const { response, body } = result.value;
      if (!response.ok || !body || !Array.isArray(body.items) || body.items.length === 0) return null;
      return body.items.map(String);
    };

    const locations = read(results[0]);
    const cuisines = read(results[1]);
    state.locations = locations || [];
    state.cuisines = cuisines || [];
    state.dropdownsUnavailable = !locations || !cuisines;
    applyDropdownMode();
  }

  function applyDropdownMode() {
    const unavailable = state.dropdownsUnavailable;
    els.dropdownNote.hidden = !unavailable;
    for (const field of [els.locationField, els.cuisineField]) {
      field.classList.toggle("dropdown-unavailable", unavailable);
    }
    for (const input of [els.location, els.cuisine]) {
      if (unavailable) {
        input.removeAttribute("role");
        input.removeAttribute("aria-autocomplete");
        input.removeAttribute("aria-expanded");
        input.removeAttribute("aria-controls");
      } else {
        input.setAttribute("role", "combobox");
        input.setAttribute("aria-autocomplete", "list");
        input.setAttribute("aria-expanded", "false");
      }
    }
    els.location.setAttribute("aria-controls", "location-list");
    els.cuisine.setAttribute("aria-controls", "cuisine-list");
    if (unavailable) {
      els.location.removeAttribute("aria-controls");
      els.cuisine.removeAttribute("aria-controls");
      els.location.placeholder = "Type a Bangalore locality...";
      els.cuisine.placeholder = "Type a cuisine or leave blank for any";
      closeList(locationCombo);
      closeList(cuisineCombo);
    } else {
      els.location.placeholder = "Search Bangalore locality...";
      els.cuisine.placeholder = ANY_CUISINE;
    }
  }

  async function refreshConnection({ loadDropdowns = true } = {}) {
    const ok = await checkHealth();
    if (ok && loadDropdowns) await loadMeta();
    return ok;
  }

  /* ---------- Combobox ---------- */

  function createCombobox({ input, list, options, includeAny = false, onChange }) {
    const combo = {
      input,
      list,
      options,
      includeAny,
      active: -1,
      open: false,
      items: [],
    };

    const available = () => !state.dropdownsUnavailable;

    function allOptions() {
      const base = combo.options();
      return combo.includeAny ? [ANY_CUISINE, ...base] : base;
    }

    function filtered() {
      const query = input.value.trim().toLocaleLowerCase();
      const items = allOptions();
      if (!query) return items;
      const selectedExact = items.some((item) => item.toLocaleLowerCase() === query);
      if (selectedExact && !combo.typed) return items;
      return items.filter((item) => item.toLocaleLowerCase().includes(query));
    }

    function render() {
      combo.items = filtered();
      const current = input.value.trim().toLocaleLowerCase();
      if (!combo.items.length) {
        list.innerHTML = `<li class="option-empty" role="presentation">No matching options. You can keep the text you typed.</li>`;
        return;
      }
      list.innerHTML = combo.items
        .map((item, index) => {
          const selected = item.toLocaleLowerCase() === current;
          const active = index === combo.active ? " is-active" : "";
          return `<li id="${list.id}-option-${index}" class="option${active}" role="option" aria-selected="${selected}" data-index="${index}">${escapeHtml(item)}</li>`;
        })
        .join("");
      const activeEl = list.querySelector(".option.is-active");
      if (activeEl) {
        activeEl.scrollIntoView({ block: "nearest" });
        input.setAttribute("aria-activedescendant", activeEl.id);
      } else {
        input.removeAttribute("aria-activedescendant");
      }
    }

    combo.openList = (showAll = false) => {
      if (!available() || input.disabled) return;
      if (showAll) combo.typed = false;
      const wasOpen = combo.open && !list.hidden;
      combo.open = true;
      combo.closing = false;
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
      render();
      if (!wasOpen && window.ZomatoMotion) {
        window.ZomatoMotion.onListOpen(list);
        window.ZomatoMotion.animateChevron(combo.chevron, true);
      }
    };

    combo.close = () => closeList(combo);
    combo.render = render;
    combo.choose = (index) => {
      const value = combo.items[index];
      if (value === undefined) return;
      input.value = value;
      combo.typed = false;
      closeList(combo);
      if (onChange) onChange();
    };

    input.addEventListener("focus", () => combo.openList(true));
    input.addEventListener("click", () => combo.openList(true));
    input.addEventListener("input", () => {
      combo.typed = true;
      combo.active = -1;
      if (onChange) onChange();
      if (available()) combo.openList(false);
    });
    input.addEventListener("keydown", (event) => {
      if (!available()) return;
      if (event.key === "ArrowDown") {
        event.preventDefault();
        if (!combo.open) {
          combo.openList(true);
          combo.active = 0;
        } else if (combo.items.length) {
          combo.active = (combo.active + 1) % combo.items.length;
        }
        render();
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        if (!combo.open) combo.openList(true);
        if (combo.items.length) {
          combo.active = combo.active <= 0 ? combo.items.length - 1 : combo.active - 1;
        }
        render();
      } else if (event.key === "Enter") {
        if (combo.open && combo.active >= 0) {
          event.preventDefault();
          combo.choose(combo.active);
        } else if (combo.open) {
          closeList(combo);
        }
      } else if (event.key === "Escape") {
        if (combo.open) {
          event.preventDefault();
          closeList(combo);
        }
      } else if (event.key === "Tab") {
        closeList(combo);
      }
    });

    list.addEventListener("mousedown", (event) => {
      const option = event.target.closest(".option");
      if (!option) return;
      event.preventDefault();
      combo.choose(Number(option.dataset.index));
    });

    return combo;
  }

  function closeList(combo) {
    const wasOpen = combo.open && !combo.list.hidden;
    combo.open = false;
    combo.active = -1;
    combo.input.setAttribute("aria-expanded", "false");
    combo.input.removeAttribute("aria-activedescendant");

    const finish = () => {
      if (combo.open) return;
      combo.closing = false;
      combo.list.hidden = true;
    };

    if (wasOpen && window.ZomatoMotion) {
      combo.closing = true;
      window.ZomatoMotion.animateChevron(combo.chevron, false);
      window.ZomatoMotion.onListClose(combo.list, finish);
      return;
    }
    finish();
  }

  const locationCombo = createCombobox({
    input: els.location,
    list: els.locationList,
    options: () => state.locations,
    onChange: clearLocationError,
  });
  locationCombo.chevron = els.locationChevron;

  const cuisineCombo = createCombobox({
    input: els.cuisine,
    list: els.cuisineList,
    options: () => state.cuisines,
    includeAny: true,
  });
  cuisineCombo.chevron = els.cuisineChevron;

  document.addEventListener("mousedown", (event) => {
    if (!els.locationField.contains(event.target)) closeList(locationCombo);
    if (!els.cuisineField.contains(event.target)) closeList(cuisineCombo);
  });

  /* ---------- Form controls ---------- */

  const segments = Array.from(document.querySelectorAll(".segment"));

  function selectBudget(value, focus = false) {
    state.budget = value;
    segments.forEach((button) => {
      const selected = button.dataset.budget === value;
      button.classList.toggle("is-selected", selected);
      button.setAttribute("aria-checked", String(selected));
      button.tabIndex = selected ? 0 : -1;
      if (selected && focus) button.focus();
    });
  }

  segments.forEach((button, index) => {
    button.addEventListener("click", () => selectBudget(button.dataset.budget));
    button.addEventListener("keydown", (event) => {
      let next = null;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % segments.length;
      if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + segments.length) % segments.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = segments.length - 1;
      if (next === null) return;
      event.preventDefault();
      selectBudget(segments[next].dataset.budget, true);
    });
  });

  els.minRating.addEventListener("input", () => {
    els.minRatingValue.textContent = Number(els.minRating.value).toFixed(1);
  });

  els.numResults.addEventListener("input", () => {
    els.numResultsValue.textContent = els.numResults.value;
  });

  function showLocationError(message = "Location is required.") {
    els.locationField.classList.add("is-invalid");
    els.location.setAttribute("aria-invalid", "true");
    els.locationError.textContent = message;
    els.locationError.hidden = false;
    els.locationChevron.textContent = "error";
    if (window.gsap) window.gsap.set(els.locationChevron, { rotation: 0 });
    if (window.ZomatoMotion) window.ZomatoMotion.onValidationError(els.locationField);
  }

  function clearLocationError() {
    if (!els.locationField.classList.contains("is-invalid")) return;
    if (!els.location.value.trim()) return;
    els.locationField.classList.remove("is-invalid");
    els.location.removeAttribute("aria-invalid");
    els.locationError.hidden = true;
    els.locationChevron.textContent = "expand_more";
  }

  function setLoading(loading) {
    state.loading = loading;
    els.form.classList.toggle("is-loading", loading);
    const controls = els.form.querySelectorAll("input, textarea, button, select");
    controls.forEach((control) => {
      control.disabled = loading;
    });
    els.advanced.querySelector("summary").setAttribute("aria-disabled", String(loading));
    updateSubmitState();
  }

  function updateSubmitState() {
    if (state.loading) {
      els.submit.disabled = true;
      els.submit.classList.remove("is-unavailable");
      els.submitLabel.textContent = "Finding restaurants…";
      els.submitSpinner.hidden = false;
      return;
    }
    const unavailable = state.health === "unavailable" || state.health === "degraded";
    els.submit.disabled = unavailable;
    els.submit.classList.toggle("is-unavailable", unavailable);
    els.submitLabel.textContent = "Get recommendations";
    els.submitSpinner.hidden = true;
  }

  function buildPayload() {
    const payload = {
      location: els.location.value.trim(),
      budget: state.budget,
      top_k: Number(els.numResults.value),
      use_llm: els.useLlm.checked,
    };
    const cuisine = els.cuisine.value.trim();
    if (cuisine && cuisine.toLocaleLowerCase() !== ANY_CUISINE) payload.cuisine = cuisine;
    const rating = Number(els.minRating.value);
    if (rating > 0) payload.min_rating = Number(rating.toFixed(1));
    const additional = els.additional.value.trim();
    if (additional) payload.additional_preferences = additional;
    return payload;
  }

  async function submitRecommendation(payload) {
    const requestId = ++state.requestId;
    state.lastPayload = payload;
    state.loading = true;
    state.view = "loading";
    setLoading(true);
    renderResults();

    try {
      const { response, body } = await fetchJson(
        "/recommend",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        },
        REQUEST_TIMEOUT_MS,
      );
      if (requestId !== state.requestId) return;

      if (response.status === 422) {
        const detail = detailText(body);
        if (/location/i.test(detail) || !payload.location) {
          showLocationError("Location is required.");
          els.location.focus();
          state.view = state.lastResponse ? (hasResults(state.lastResponse) ? "results" : "empty") : "initial";
        } else {
          state.view = "failure";
          state.failureKind = "request";
          state.failureDetail = detail ? `Invalid preferences: ${detail}` : "Invalid preferences.";
        }
        return;
      }

      if (!response.ok) {
        state.view = "failure";
        state.failureKind = "request";
        const detail = detailText(body);
        state.failureDetail = detail ? `API error (${response.status}): ${detail}` : `API error (${response.status}).`;
        return;
      }

      state.lastResponse = body || {};
      state.view = hasResults(state.lastResponse) ? "results" : "empty";
    } catch (err) {
      if (requestId !== state.requestId) return;
      if (err && err.name === "AbortError") {
        state.view = "failure";
        state.failureKind = "request";
        state.failureDetail = "The recommendation request timed out.";
      } else {
        state.view = "connection";
        state.failureKind = "connection";
        state.failureDetail = "";
        state.health = "unavailable";
        renderStatus();
      }
    } finally {
      if (requestId === state.requestId) {
        setLoading(false);
        renderResults();
      }
    }
  }

  els.form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (state.loading || !apiUsable()) return;
    closeList(locationCombo);
    closeList(cuisineCombo);

    if (!els.location.value.trim()) {
      showLocationError();
      els.location.focus();
      return;
    }
    submitRecommendation(buildPayload());
  });

  let apiBaseTimer = null;
  els.apiBase.addEventListener("change", () => {
    refreshConnection();
  });
  els.apiBase.addEventListener("input", () => {
    clearTimeout(apiBaseTimer);
    apiBaseTimer = setTimeout(() => refreshConnection(), 600);
  });

  /* ---------- Rendering ---------- */

  function hasResults(data) {
    return Array.isArray(data?.results) && data.results.length > 0;
  }

  function initialStateHtml() {
    return `
      <div class="panel empty-panel">
        <div class="illustration illustration-initial">
          <img src="images/empty-plate.webp" alt="Minimalist dark ceramic dinner plate and cutlery">
        </div>
        <div class="empty-copy">
          <h2 class="display-md">Find your next meal</h2>
          <p class="body-lg">Fill in your preferences and click Get recommendations.</p>
        </div>
      </div>`;
  }

  function skeletonCard(index) {
    const widths = [
      ["160px", "128px", "75%"],
      ["176px", "144px", "80%"],
      ["144px", "96px", "66%"],
    ][index % 3];
    return `
      <article class="card skeleton-card" aria-hidden="true">
        <div class="card-header">
          <div class="card-title-group">
            <div class="skeleton sk-rank"></div>
            <div class="stack">
              <div class="skeleton sk-title" style="width:${widths[0]}"></div>
              <div class="skeleton sk-cuisine" style="width:${widths[1]}"></div>
            </div>
          </div>
          <div class="skeleton sk-rating"></div>
        </div>
        <div class="card-meta">
          <div class="skeleton sk-meta"></div>
          <div class="skeleton sk-meta sk-meta-short"></div>
        </div>
        <div class="why" style="border-color: transparent;">
          <div class="skeleton sk-line-label"></div>
          <div class="skeleton sk-line"></div>
          <div class="skeleton sk-line-short" style="width:${widths[2]}"></div>
        </div>
      </article>`;
  }

  function loadingHtml() {
    const count = Math.max(1, Math.min(10, Number(els.numResults.value) || 5));
    return `
      <div class="loading-status">
        <span class="spinner spinner-lg" aria-hidden="true"></span>
        <p class="body-md">Finding restaurants and ranking matches…</p>
      </div>
      <div class="results-heading" aria-hidden="true">
        <div class="skeleton skeleton-heading"></div>
        <div class="skeleton skeleton-subheading"></div>
      </div>
      <div class="cards">
        ${Array.from({ length: count }, (_, i) => skeletonCard(i)).join("")}
      </div>`;
  }

  function cardHtml(item, index) {
    const rank = item.rank ?? index + 1;
    const name = item.name || "Unknown";
    const cuisine = item.cuisine || "—";
    const rating = formatRating(item.rating);
    const url = safeUrl(item.url);
    const location = item.location
      ? `<div class="meta-item">
          ${icon("location_on")}
          <span class="body-md meta-location">${escapeHtml(item.location)}</span>
        </div>`
      : "";
    const explanation = item.explanation
      ? `<div class="why">
          <span class="why-label">Why this pick</span>
          <p class="body-md">${escapeHtml(item.explanation)}</p>
        </div>`
      : "";
    const link = url
      ? `<footer class="card-footer">
          <a class="zomato-link" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">
            <span>View on Zomato</span>
            ${icon("open_in_new")}
          </a>
        </footer>`
      : "";

    return `
      <article class="card">
        <header class="card-header">
          <div class="card-title-group">
            <span class="rank">#${escapeHtml(rank)}</span>
            <div class="card-title">
              <h3 class="headline-sm">${escapeHtml(name)}</h3>
              <p class="body-md cuisine">${escapeHtml(cuisine)}</p>
            </div>
          </div>
          <div class="rating-pill" aria-label="Rating ${escapeHtml(rating)}">
            <span>${escapeHtml(rating)}</span>
            ${rating === "—" ? "" : icon("star", "star", "font-variation-settings: 'FILL' 1;")}
          </div>
        </header>
        <div class="card-meta">
          <div class="meta-item">
            ${icon("payments")}
            <span class="body-md meta-cost">${escapeHtml(formatCost(item.estimated_cost))}</span>
          </div>
          ${location}
        </div>
        ${explanation}
        ${link}
      </article>`;
  }

  function querySummary(query) {
    if (!query || typeof query !== "object") return "—";
    const parts = [];
    if (query.location) parts.push(String(query.location));
    if (query.budget) parts.push(String(query.budget));
    if (query.cuisine) parts.push(String(query.cuisine));
    if (query.min_rating !== null && query.min_rating !== undefined && Number(query.min_rating) > 0) {
      parts.push(`minimum rating ${Number(query.min_rating).toFixed(1)}`);
    }
    if (query.additional_preferences) parts.push(String(query.additional_preferences));
    return parts.join(", ") || "—";
  }

  function runDetailsHtml(data) {
    const meta = data.meta || {};
    const value = (v) => (v === null || v === undefined ? "—" : String(v));
    return `
      <details class="disclosure run-details">
        <summary class="disclosure-summary">
          <span>Run details</span>
          ${icon("expand_more", "disclosure-icon")}
        </summary>
        <dl class="disclosure-body run-grid body-md">
          <div>
            <dt>candidates considered:</dt>
            <dd>${escapeHtml(value(meta.candidates_considered))}</dd>
          </div>
          <div>
            <dt>LLM used:</dt>
            <dd>${escapeHtml(value(meta.llm_used))}</dd>
          </div>
          <div>
            <dt>fallback:</dt>
            <dd>${escapeHtml(value(meta.fallback))}</dd>
          </div>
          <div class="full">
            <dt>query:</dt>
            <dd>${escapeHtml(querySummary(data.query))}</dd>
          </div>
        </dl>
      </details>`;
  }

  function resultsHtml(data) {
    const results = data.results || [];
    const meta = data.meta || {};
    const fallback = Boolean(meta.fallback);
    const banners = [];

    if (fallback) {
      banners.push(`
        <div class="banner banner-warning" role="region" aria-label="Heuristic ranking notice">
          ${icon("warning")}
          <p>Showing heuristic rankings — the LLM was unavailable or returned invalid output. Explanations may be simpler than usual.</p>
        </div>`);
    } else if (data.summary) {
      banners.push(`
        <div class="banner banner-success" role="region" aria-label="AI recommendation summary">
          <p>${escapeHtml(data.summary)}</p>
        </div>`);
    }

    const candidates = meta.candidates_considered;
    const ranking = fallback || meta.llm_used === false ? "Heuristic ranking" : "Ranked by AI";
    const metaLine = candidates === null || candidates === undefined
      ? ranking
      : `${formatCount(candidates)} candidates considered · ${ranking}`;

    return `
      ${banners.join("")}
      <div class="results-heading">
        <h2 class="headline-lg">Top ${results.length} recommendations</h2>
        <p class="results-meta">${escapeHtml(metaLine)}</p>
      </div>
      <div class="cards">
        ${results.map(cardHtml).join("")}
      </div>
      ${runDetailsHtml(data)}`;
  }

  function emptyHtml(data) {
    const rawHints = Array.isArray(data?.hints) ? data.hints.map(String) : [];
    const hints = rawHints.filter((hint) => !/^no restaurants matched/i.test(hint.trim()));
    const list = hints.length ? hints : DEFAULT_HINTS;
    return `
      <div class="panel empty-panel">
        <div class="illustration illustration-empty">
          <img src="images/no-matches.webp" alt="Muted magnifying glass on a dark tabletop">
        </div>
        <div class="empty-copy empty-copy-wide">
          <h2 class="headline-lg">No restaurants matched those filters.</h2>
          <p class="body-md">Try relaxing your search: broaden location spelling, lower the minimum rating, clear cuisine, or pick a different budget band.</p>
        </div>
        <div class="suggestions">
          <h3>Suggestions</h3>
          <ul>
            ${list.map((hint) => `<li>${escapeHtml(hint)}</li>`).join("")}
          </ul>
        </div>
      </div>`;
  }

  function connectionHtml() {
    const base = escapeHtml(apiBase() || FALLBACK_API_BASE);
    const title = state.health === "degraded"
      ? "Restaurant data is unavailable"
      : "Cannot reach the recommendation service";
    const message = state.health === "degraded" && state.failureDetail
      ? escapeHtml(state.failureDetail)
      : `Check that the API is running at ${base}, then try again.`;
    const detail = state.failureKind === "request" && state.failureDetail
      ? `<p class="error-detail">${escapeHtml(state.failureDetail)}</p>`
      : "";
    return `
      <div class="banner banner-error" role="alert">
        ${icon("error")}
        <p>Recommendation failed. Check the API and try again.</p>
      </div>
      <div class="panel error-panel">
        <div class="error-icon">${icon("cloud_off")}</div>
        <div class="empty-copy">
          <h2 class="headline-lg">${title}</h2>
          <p class="body-md">${message}</p>
        </div>
        ${detail}
        <button id="retry-button" type="button" class="btn btn-secondary">
          ${icon("refresh")}
          <span>Retry</span>
        </button>
      </div>`;
  }

  function failureHtml() {
    return `
      <div class="banner banner-error" role="alert">
        ${icon("error")}
        <p>Recommendation failed. Check the API and try again.</p>
      </div>
      <div class="panel error-panel">
        <div class="error-icon">${icon("error")}</div>
        <div class="empty-copy">
          <h2 class="headline-lg">Recommendation failed</h2>
          <p class="body-md">Check the API and try again.</p>
        </div>
        ${state.failureDetail ? `<p class="error-detail">${escapeHtml(state.failureDetail)}</p>` : ""}
        <button id="retry-button" type="button" class="btn btn-secondary">
          ${icon("refresh")}
          <span>Retry</span>
        </button>
      </div>`;
  }

  function renderResults() {
    els.results.setAttribute("aria-busy", String(state.view === "loading"));
    let html = "";
    switch (state.view) {
      case "loading":
        html = loadingHtml();
        break;
      case "results":
        html = resultsHtml(state.lastResponse || {});
        break;
      case "empty":
        html = emptyHtml(state.lastResponse || {});
        break;
      case "connection":
        html = connectionHtml();
        break;
      case "failure":
        html = failureHtml();
        break;
      default:
        html = initialStateHtml();
    }
    els.results.innerHTML = html;

    const retry = $("retry-button");
    if (retry) retry.addEventListener("click", onRetry);

    if (window.ZomatoMotion) window.ZomatoMotion.onResultsRendered(state.view);
  }

  async function onRetry() {
    const retry = $("retry-button");
    if (retry) retry.disabled = true;
    const failedRequest = state.view === "failure" || state.failureKind === "request";
    const ok = await refreshConnection();
    if (!ok) {
      if (state.view !== "connection") {
        state.view = "connection";
        renderResults();
      }
      const again = $("retry-button");
      if (again) again.disabled = false;
      return;
    }
    if ((failedRequest || state.lastPayload) && state.lastPayload && (state.view === "connection" || state.view === "failure")) {
      if (!els.location.value.trim()) {
        state.view = "initial";
        renderResults();
        showLocationError();
        return;
      }
      await submitRecommendation(state.lastPayload);
      return;
    }
    if (state.view === "connection" || state.view === "failure") {
      state.view = state.lastResponse ? (hasResults(state.lastResponse) ? "results" : "empty") : "initial";
      renderResults();
    }
  }

  window.addEventListener("focus", () => {
    if (state.health === "unavailable" || state.health === "degraded") refreshConnection();
  });

  setInterval(() => {
    if (!state.loading && (state.health === "unavailable" || state.health === "degraded")) {
      refreshConnection();
    }
  }, 15000);

  els.apiBase.value = state.apiBase;
  applyDropdownMode();
  renderStatus();
  updateSubmitState();
  renderResults();
  refreshConnection();
})();
