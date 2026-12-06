const searchForm = document.querySelector("#live-search");
const input = searchForm.elements.query;
const button = searchForm.querySelector("button");
const status = searchForm.querySelector(".search-status");
const results = document.querySelector("#search-results");
const heading = results.querySelector("h2");
const list = results.querySelector(".match-list");

function artworkMatch(artwork) {
  const item = document.createElement("li");
  const title = document.createElement("h3");
  const link = document.createElement("a");
  link.href = `https://www.artic.edu/artworks/${Number(artwork.id)}`;
  link.textContent = artwork.title;
  title.append(link);

  const metadata = document.createElement("p");
  metadata.textContent = [artwork.artist, artwork.date, `Object ${artwork.id}`].filter(Boolean).join(" · ");
  const description = document.createElement("p");
  description.textContent = artwork.description;
  item.append(title, metadata, description);
  return item;
}

searchForm.hidden = false;
searchForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = input.value.trim();
  if (query.length < 2) {
    status.textContent = "Enter at least two characters.";
    return;
  }

  button.disabled = true;
  results.hidden = true;
  list.replaceChildren();
  status.textContent = "Searching the catalogue…";
  try {
    const endpoint = location.origin === "https://adventurewave-labs.github.io"
      ? searchForm.dataset.searchUrl
      : "/api/search";
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
      signal: AbortSignal.timeout(15000),
    });
    if (response.status === 503) {
      status.textContent = "The live index is warming up. Try again shortly.";
      return;
    }
    if (response.status === 429) {
      status.textContent = "Search is busy. Try again shortly.";
      return;
    }
    if (!response.ok) throw new Error("Search request failed");
    const { indexed, sources } = await response.json();
    if (!sources.length) {
      status.textContent = "No close matches. Try an artist, subject, or medium.";
      return;
    }
    list.append(...sources.map(artworkMatch));
    results.hidden = false;
    status.textContent = `${sources.length} ${sources.length === 1 ? "match" : "matches"} from ${indexed} indexed records.`;
    heading.focus();
  } catch {
    status.textContent = "Live search is unavailable. Try again in a moment.";
  } finally {
    button.disabled = false;
  }
});
