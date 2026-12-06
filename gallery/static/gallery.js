const get = (id) => document.getElementById(id);
const form = get("ask-form");
const question = get("question");
const submit = get("ask");
const build = get("build");
const begin = get("begin");
const useModel = get("use-model");
const stages = Array.from(document.querySelectorAll("[data-stage]"));
const formatter = new Intl.NumberFormat("en");
const localImages = {16568: "/water-lilies.jpg", 20684: "/rainy-day.jpg", 77333: "/great-wave.jpg"};
const active = ["fetch", "vectorize", "open"];
let asking = false;
let hasIndex = false;
let hasProvider = false;
let starting = false;
let pollTimer;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function statusLabel(node, text, tone = "") {
  if (node.textContent !== text) node.textContent = text;
  node.dataset.tone = tone;
}

function setComposer() {
  submit.disabled = !hasIndex || asking;
  useModel.disabled = !hasProvider || asking;
  const hint = !hasIndex ? "Build the index to enable search."
    : hasProvider ? "Search the museum sample."
      : "Retrieval only · Set OPENROUTER_API_KEY for answers.";
  get("ask-hint").textContent = hint;
}

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload) {
    throw new Error(typeof payload?.detail === "string" ? payload.detail : "The request could not finish.");
  }
  return payload;
}

function mib(bytes) {
  return formatter.format(Math.round(bytes / 1048576)) + " MiB";
}

function renderStatus(status) {
  const {state, index, generation} = status;
  const isWorking = active.includes(state);
  hasIndex = Boolean(index);
  hasProvider = generation.configured;
  setComposer();
  const labels = {empty: "Ready to build", fetch: "Importing", vectorize: "Vectorizing", open: "Opening", ready: "Online", failed: "Import failed"};
  statusLabel(get("index-badge"), labels[state], state === "ready" ? "ready" : state === "failed" ? "error" : isWorking ? "active" : "");

  for (const [position, row] of stages.entries()) {
    const current = active.indexOf(state);
    const complete = state === "ready" || (isWorking && position < current);
    const running = isWorking && position === current;
    row.dataset.tone = complete ? "ready" : running ? "active" : "";
    row.querySelector(".step-state").textContent = complete ? "Done" : running ? "Running" : "Waiting";
  }
  const counts = status.scanned ? formatter.format(status.scanned) + " entries scanned" : "";
  const transfer = status.bytes ? mib(status.bytes) + (state === "fetch" && status.total_bytes ? " / " + mib(status.total_bytes) : "") : "";
  get("fetch-detail").textContent = [transfer, counts].filter(Boolean).join(" · ") || "Art Institute public data export";
  get("vector-detail").textContent = status.selected
    ? formatter.format(status.embedded || 0) + " / " + formatter.format(status.selected) + " vectors · 384D"
    : "BGE Small · 384 dimensions";
  get("open-detail").textContent = index ? formatter.format(index.count) + " artworks · Qdrant" : "Qdrant · cosine similarity";
  build.disabled = isWorking || starting;
  begin.hidden = hasIndex || isWorking;
  begin.disabled = starting;
  get("return-to-question").hidden = !hasIndex;
  build.firstChild.textContent = isWorking ? "Building index " : index ? "Rebuild index " : "Build index ";

  const time = status.elapsed_ms > 0 ? Math.max(1, Math.round(status.elapsed_ms / 1000)) + " s" : "";
  const revision = index?.source_modified ? new Date(index.source_modified) : null;
  const exportDate = revision && !Number.isNaN(revision.getTime())
    ? new Intl.DateTimeFormat("en", {dateStyle: "medium", timeZone: "UTC"}).format(revision) : "";
  get("pipeline-note").textContent = state === "failed" ? status.error
    : isWorking ? [time, index ? "The existing index remains searchable." : ""].filter(Boolean).join(" · ")
      : index ? [exportDate ? "Museum export " + exportDate : "", time ? "Built in " + time : ""].filter(Boolean).join(" · ")
        : "Fetch the museum’s export and build a local vector index.";
}

async function poll() {
  clearTimeout(pollTimer);
  try {
    const status = await api("/api/status");
    renderStatus(status);
    if (active.includes(status.state) || starting) pollTimer = setTimeout(poll, 750);
  } catch {
    statusLabel(get("index-badge"), "Unavailable", "error");
    get("pipeline-note").textContent = "The preview server is unreachable. Reconnect to continue.";
    pollTimer = setTimeout(poll, 2500);
  }
}

begin.addEventListener("click", () => {
  get("pipeline").scrollIntoView({block: "nearest"});
  build.click();
});

build.addEventListener("click", async () => {
  starting = true;
  build.disabled = true;
  begin.disabled = true;
  try {
    await api("/api/import", {});
  } catch (error) {
    if (error.message !== "An import is already running.") {
      statusLabel(get("index-badge"), "Unavailable", "error");
      get("pipeline-note").textContent = error.message;
      build.disabled = false;
      begin.disabled = false;
      return;
    }
  } finally {
    starting = false;
  }
  await poll();
});

function sourceCard(source, i) {
  const item = element("li");
  const detail = element("details", "source");
  detail.id = "artwork-" + source.id;
  const summary = element("summary");
  const number = String(i + 1).padStart(2, "0");
  const figure = element("span", "thumb", number);
  figure.setAttribute("aria-hidden", "true");
  const image = new Image();
  image.alt = "";
  image.loading = "lazy";
  image.addEventListener("load", () => figure.replaceChildren(image));
  image.src = localImages[source.id] || "https://www.artic.edu/iiif/2/" + encodeURIComponent(source.image_id) + "/full/200,/0/default.jpg";
  figure.append(image);
  image.addEventListener("error", () => image.remove());
  const caption = element("span");
  caption.append(element("span", "source-title", source.title),
    element("span", "source-info", [source.artist, source.date].filter(Boolean).join(" · ")));
  const score = element("span", "source-score", source.score.toFixed(3));
  score.title = "Cosine similarity";
  summary.append(figure, caption, score);
  const content = element("div", "source-body");
  content.append(element("p", "", source.description));
  const metadata = [source.kind, source.place, source.medium].filter(Boolean).join(" · ");
  if (metadata) content.append(element("p", "source-info", metadata));
  const link = element("a", "", "Open museum record ↗");
  link.href = "https://www.artic.edu/artworks/" + source.id;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  content.append(link);
  detail.append(summary, content);
  item.append(detail);
  return item;
}

function citation(source, index) {
  const button = element("button", "cite", String(index + 1));
  button.type = "button";
  button.setAttribute("aria-label", "Open evidence " + (index + 1) + ", " + source.title);
  button.addEventListener("click", () => {
    const card = get("artwork-" + source.id);
    card.open = true;
    card.querySelector("summary").focus();
    card.scrollIntoView({block: "nearest"});
  });
  return button;
}

function renderResult(result) {
  const {mode, sources, paragraphs} = result;
  const summary = get("result-summary");
  summary.replaceChildren(element("p", "answer-question", result.question));
  get("source-list").replaceChildren(...sources.map(sourceCard));
  get("evidence").hidden = sources.length === 0;
  const labels = {
    answered: ["OpenRouter answer", "ready"], retrieval: ["Vector search", "ready"],
    no_matches: ["No strong match", ""], insufficient: ["Insufficient evidence", ""],
    provider_error: ["Vector search", "error"],
  };
  statusLabel(get("results-badge"), ...labels[mode]);
  const notes = {
    retrieval: useModel.checked && !hasProvider ? "Add an OpenRouter key to generate an answer from these records." : "Explore the matched museum records below.",
    no_matches: "This index found no strong match. Try an artist, artwork, or theme from the sample.",
    insufficient: "The retrieved museum records did not contain enough evidence to answer the question.",
    provider_error: result.message,
  };
  if (notes[mode]) summary.append(element("p", "answer-note", notes[mode]));
  for (const paragraph of paragraphs) {
    const text = element("p", "answer-text", paragraph.text);
    for (const id of paragraph.citations) {
      const position = sources.findIndex((source) => source.id === id);
      if (position >= 0) text.append(citation(sources[position], position));
    }
    summary.append(text);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = question.value.trim();
  if (asking || !hasIndex || !query) return;
  asking = true;
  setComposer();
  statusLabel(get("results-badge"), "Searching", "active");
  get("result-summary").replaceChildren(element("p", "answer-note", "Searching the vector index…"));
  get("evidence").hidden = true;
  get("results-title").scrollIntoView({block: "start"});
  try {
    renderResult(await api("/api/ask", {question: query, generate: useModel.checked}));
  } catch (error) {
    statusLabel(get("results-badge"), "Search unavailable", "error");
    get("result-summary").replaceChildren(element("p", "answer-note", error.message));
  } finally {
    asking = false;
    setComposer();
  }
});

for (const suggestion of document.querySelectorAll("[data-question]")) {
  suggestion.addEventListener("click", () => {
    question.value = suggestion.dataset.question;
    if (hasIndex && !asking) form.requestSubmit();
    else question.focus();
  });
}

if (window.location.protocol === "file:") {
  get("file-preview").hidden = false;
  form.hidden = true;
  document.querySelector(".workspace").hidden = true;
  document.querySelector(".masthead nav").hidden = true;
  document.querySelector(".skip-link").setAttribute("href", "#file-preview");
  document.querySelector(".skip-link").textContent = "Skip to the launch link";
} else {
  poll();
}
