const searchForm = document.querySelector("search form");
const searchProgress = document.querySelector("#search-progress");
searchForm.addEventListener("submit", () => {
  searchProgress.textContent = "Hledám na úložištích…";
});
window.addEventListener("pageshow", () => {
  searchProgress.textContent = "";
});

const checks = [...document.querySelectorAll(".entry-check")];
const selectAll = document.querySelector("#select-all");
const copyButton = document.querySelector("#copy-selected");
const count = document.querySelector("#selection-count");
const status = document.querySelector("#copy-status");
const fallback = document.querySelector("#copy-fallback");
const manualLinks = document.querySelector("#manual-links");

function updateSelection() {
  const total = checks.filter(check => check.checked).length;
  selectAll.checked = total === checks.length;
  selectAll.indeterminate = total > 0 && total < checks.length;
  copyButton.disabled = total === 0;
  count.textContent = total ? `Vybráno ${total}` : "";
}

async function copyLinks(links) {
  fallback.hidden = true;
  if (navigator.clipboard) {
    try {
      await navigator.clipboard.writeText(links);
      status.textContent = "Odkazy jsou ve schránce.";
      return true;
    } catch {
      // Clipboard access can be blocked by the browser.
    }
  }
  fallback.hidden = false;
  manualLinks.value = links;
  manualLinks.focus();
  manualLinks.select();
  status.textContent = "Odkazy jsou připravené k ručnímu zkopírování.";
  return false;
}

if (selectAll) {
  selectAll.addEventListener("change", () => {
    checks.forEach(check => { check.checked = selectAll.checked; });
    updateSelection();
  });
  checks.forEach(check => check.addEventListener("change", updateSelection));
  copyButton.addEventListener("click", () => {
    const links = checks.filter(check => check.checked).map(check => check.value);
    copyLinks([...new Set(links)].join("\n"));
  });
  window.addEventListener("pageshow", updateSelection);
}

document.querySelectorAll(".direct").forEach(button => {
  button.addEventListener("click", async () => {
    button.disabled = true;
    status.textContent = "Získávám přímý odkaz…";
    try {
      const response = await fetch("/api/direct/webshare", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({id: button.dataset.id}),
      });
      const result = await response.json();
      if (!response.ok) {
        status.textContent = result.error;
        return;
      }
      if (await copyLinks(result.url)) {
        button.textContent = "Zkopírováno";
        setTimeout(() => { button.textContent = "Přímý odkaz"; }, 1500);
      }
    } catch {
      status.textContent = "Přímý odkaz se nepodařilo načíst.";
    } finally {
      button.disabled = false;
    }
  });
});

const multiFilters = [...document.querySelectorAll(".multi-select")];

for (const filter of multiFilters) {
  const summary = filter.querySelector("summary");
  const selection = filter.querySelector(".filter-selection");
  const options = [...filter.querySelectorAll("input[type=checkbox]")];
  const all = options.find(option => option.value === "all");
  const specific = options.filter(option => option !== all);

  function updateFilter() {
    selection.textContent = options.filter(option => option.checked).map(option => option.dataset.label).join(", ");
    selection.title = selection.textContent;
  }

  filter.addEventListener("change", (event) => {
    if (event.target === all && all.checked) specific.forEach(option => { option.checked = false; });
    all.checked = !specific.some(option => option.checked);
    updateFilter();
  });
  filter.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && filter.open) {
      filter.open = false;
      summary.focus();
    }
  });
  window.addEventListener("pageshow", updateFilter);
}

document.addEventListener("click", (event) => {
  for (const filter of multiFilters) {
    if (filter.open && !filter.contains(event.target)) filter.open = false;
  }
});

document.querySelectorAll(".copy-entry").forEach(button => {
  button.addEventListener("click", async () => {
    if (!await copyLinks(button.dataset.url)) return;
    button.textContent = "Zkopírováno";
    setTimeout(() => { button.textContent = "Kopírovat odkaz"; }, 1500);
  });
});

const queryInput = document.querySelector("#q");
const suggestions = document.querySelector("#query-suggestions");
const historyKey = "omnisearch.recentSearches";
const suggestionKey = value => value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().trim();
let pendingSuggestions;
let suggestionController;
let activeSuggestion = -1;

queryInput.setAttribute("role", "combobox");
queryInput.setAttribute("aria-autocomplete", "list");
queryInput.setAttribute("aria-controls", suggestions.id);
queryInput.setAttribute("aria-expanded", "false");

function searchHistory() {
  try {
    const history = JSON.parse(localStorage.getItem(historyKey));
    return Array.isArray(history) ? history.filter(value => typeof value === "string").slice(0, 20) : [];
  } catch {
    return [];
  }
}

function closeSuggestions() {
  clearTimeout(pendingSuggestions);
  pendingSuggestions = undefined;
  suggestionController?.abort();
  suggestionController = undefined;
  suggestions.replaceChildren();
  suggestions.hidden = true;
  queryInput.setAttribute("aria-expanded", "false");
  queryInput.removeAttribute("aria-activedescendant");
  activeSuggestion = -1;
}

function showSuggestions(values) {
  const options = values.map((value, index) => {
    const option = document.createElement("li");
    option.id = "query-suggestion-" + index;
    option.setAttribute("role", "option");
    option.setAttribute("aria-selected", "false");
    option.textContent = value;
    return option;
  });
  suggestions.replaceChildren(...options);
  suggestions.hidden = !values.length;
  queryInput.setAttribute("aria-expanded", String(!suggestions.hidden));
  queryInput.removeAttribute("aria-activedescendant");
  activeSuggestion = -1;
}

function selectSuggestion(index) {
  const options = [...suggestions.children];
  activeSuggestion = (index + options.length) % options.length;
  options.forEach((option, index) => option.setAttribute("aria-selected", String(index === activeSuggestion)));
  const active = options[activeSuggestion];
  queryInput.setAttribute("aria-activedescendant", active.id);
  active.scrollIntoView({block: "nearest"});
}

function acceptSuggestion(option) {
  queryInput.value = option.textContent;
  closeSuggestions();
  searchForm.requestSubmit();
}

async function loadSuggestions(query) {
  const controller = new AbortController();
  suggestionController = controller;
  const key = suggestionKey(query);
  const recent = searchHistory().filter(value => {
    const normalized = suggestionKey(value);
    return normalized !== key && normalized.startsWith(key);
  }).slice(0, 8);
  showSuggestions(recent);
  const params = new URLSearchParams({q: query});
  const filters = new FormData(searchForm);
  for (const filter of ["source", "kind"]) {
    for (const value of filters.getAll(filter)) params.append(filter, value);
  }
  let remote = [];
  try {
    const response = await fetch("/api/suggestions?" + params, {signal: controller.signal});
    if (response.ok) remote = (await response.json()).suggestions ?? [];
  } catch {
    // Recent searches remain available if a source is unreachable.
  }
  if (controller.signal.aborted || document.activeElement !== queryInput) return;
  suggestionController = undefined;
  const highlighted = suggestions.children[activeSuggestion]?.textContent;
  const values = new Map();
  for (const value of [...recent, ...remote]) {
    const normalized = suggestionKey(value);
    if (normalized && normalized !== key && !values.has(normalized)) values.set(normalized, value);
  }
  const matches = [...values.values()].slice(0, 8);
  showSuggestions(matches);
  if (matches.includes(highlighted)) selectSuggestion(matches.indexOf(highlighted));
}

queryInput.addEventListener("input", event => {
  closeSuggestions();
  const query = queryInput.value.trim();
  if (!event.isComposing && query.length >= 2) {
    pendingSuggestions = setTimeout(() => {
      pendingSuggestions = undefined;
      loadSuggestions(query);
    }, 250);
  }
});
queryInput.addEventListener("compositionend", () => queryInput.dispatchEvent(new Event("input")));
queryInput.addEventListener("blur", closeSuggestions);
queryInput.addEventListener("keydown", event => {
  if (event.isComposing) return;
  if (event.key === "Escape" && (pendingSuggestions || suggestionController || !suggestions.hidden)) {
    event.preventDefault();
    closeSuggestions();
  } else if (!suggestions.hidden && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
    event.preventDefault();
    const next = event.key === "ArrowDown" ? activeSuggestion + 1 : activeSuggestion < 0 ? -1 : activeSuggestion - 1;
    selectSuggestion(next);
  } else if (!suggestions.hidden && event.key === "Enter" && activeSuggestion >= 0) {
    event.preventDefault();
    acceptSuggestion(suggestions.children[activeSuggestion]);
  }
});
suggestions.addEventListener("pointerdown", event => event.preventDefault());
suggestions.addEventListener("click", event => {
  const option = event.target.closest('[role="option"]');
  if (option) acceptSuggestion(option);
});
searchForm.addEventListener("submit", () => {
  closeSuggestions();
  const query = queryInput.value.trim();
  const key = suggestionKey(query);
  try {
    const recent = searchHistory().filter(value => suggestionKey(value) !== key);
    localStorage.setItem(historyKey, JSON.stringify([query, ...recent].slice(0, 20)));
  } catch {
    // Search works when browser storage is unavailable.
  }
});

function loadBackupPreview(thumb) {
  const backup = thumb.dataset.backupThumbnail;
  const frame = thumb.querySelector(".preview-image");
  const current = frame.querySelector("img");
  if (!backup || current?.src === backup) return;
  if (current) {
    current.src = backup;
    current.hidden = false;
    return;
  }
  const image = new Image(320, 180);
  image.alt = "";
  image.loading = "lazy";
  image.decoding = "async";
  watchPreview(thumb, image);
  image.src = backup;
  frame.append(image);
}

function watchPreview(thumb, image) {
  function showImage() {
    image.hidden = false;
    thumb.classList.add("has-image");
  }
  function hideImage() {
    image.hidden = true;
    thumb.classList.remove("has-image");
    loadBackupPreview(thumb);
  }
  image.addEventListener("load", showImage);
  image.addEventListener("error", hideImage);
  if (image.complete && image.hasAttribute("src")) {
    if (image.naturalWidth) showImage();
    else hideImage();
  }
}

document.querySelectorAll(".media-thumb img").forEach(image => {
  watchPreview(image.closest(".media-thumb"), image);
});

const mediaLanguages = new Intl.DisplayNames(["cs"], {type: "language"});

function renderMediaDetails(row, data) {
  for (const key of ["quality", "duration", "resolution"]) {
    if (!data[key]) continue;
    for (const field of row.querySelectorAll('[data-media="' + key + '"]')) {
      field.textContent = data[key];
      field.hidden = false;
    }
  }
  if (data.thumbnail) {
    const thumb = row.querySelector(".media-thumb");
    const image = thumb.querySelector("img");
    thumb.dataset.backupThumbnail = data.thumbnail;
    if (!image || image.hidden) loadBackupPreview(thumb);
  }
  for (const key of ["audio_languages", "subtitle_languages"]) {
    const values = data[key]?.map(code => mediaLanguages.of(code));
    const text = values?.join(", ") || (key === "subtitle_languages" && data.has_captions ? "Dostupné" : "");
    if (text) {
      const field = row.querySelector('[data-detail="' + key + '"]');
      field.querySelector("dd").textContent = text;
      field.hidden = false;
    }
  }
  const technical = row.querySelector(".media-technical");
  for (const [label, tracks] of [["Video", data.video_tracks], ["Audio", data.audio_tracks]]) {
    (tracks ?? []).filter(track => Object.keys(track).length).forEach((track, index, populated) => {
      const group = document.createElement("div");
      const heading = document.createElement("strong");
      heading.textContent = populated.length > 1 ? label + " " + (index + 1) : label;
      const fields = document.createElement("dl");
      for (const [name, value] of Object.entries(track)) {
        const term = document.createElement("dt");
        const detail = document.createElement("dd");
        term.textContent = name;
        detail.textContent = value;
        fields.append(term, detail);
      }
      group.append(heading, fields);
      technical.append(group);
    });
  }
  technical.hidden = !technical.children.length;
}

const mediaQueue = [];
let activeMedia = 0;

async function loadMedia(row) {
  activeMedia++;
  try {
    const response = await fetch(row.dataset.mediaUrl);
    if (response.ok) renderMediaDetails(row, await response.json());
  } catch {
    // Metadata already supplied by the search result stays visible.
  } finally {
    activeMedia--;
    loadQueuedMedia();
  }
}

function loadQueuedMedia() {
  while (activeMedia < 3 && mediaQueue.length) loadMedia(mediaQueue.shift());
}

const mediaRows = document.querySelectorAll("[data-media-url]");
if (mediaRows.length) {
  const mediaObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      mediaObserver.unobserve(entry.target);
      mediaQueue.push(entry.target);
    }
    loadQueuedMedia();
  }, {rootMargin: "250px 0px"});
  mediaRows.forEach(row => mediaObserver.observe(row));
}
