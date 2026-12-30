(() => {
  const nav = document.querySelector("nav");
  const input = nav.querySelector("input[type=search]");
  const groups = nav.querySelectorAll(":scope > section");
  const results = nav.querySelector("#results");
  const status = nav.querySelector("#empty");
  results.before(status);
  status.textContent = "";
  status.hidden = false;
  status.setAttribute("role", "status");
  input.setAttribute("aria-controls", "results");
  input.maxLength = 256;
  let index;
  let loading = false;
  let renderedQuery = "";
  let pendingQuery = null;

  function openFirstResult() {
    if (loading) pendingQuery = input.value;
    else results.querySelector("a")?.click();
  }

  async function load() {
    loading = true;
    try {
      const response = await fetch(input.dataset.indexUrl, {mode: "same-origin"});
      if (!response.ok) throw new Error("Search unavailable");
      const entries = await response.json();
      if (!Array.isArray(entries)) throw new Error("Invalid search index");
      for (const {url, title, heading, text} of entries) {
        if (![url, title, heading, text].every(value => typeof value === "string") ||
            !url.startsWith("/") || new URL(url, location.origin).origin !== location.origin) {
          throw new Error("Invalid search entry");
        }
      }
      index = entries;
    } catch {
      pendingQuery = null;
      if (input.value.trim()) status.textContent = "Search unavailable. Edit your search to retry.";
      for (const group of groups) group.hidden = false;
      return;
    } finally {
      loading = false;
    }
    // Honor Enter once, only if the reader is still waiting for this query.
    const submitted = pendingQuery === input.value;
    update();
    if (submitted) openFirstResult();
  }

  function highlighted(tag, text, pattern) {
    const node = document.createElement(tag);
    let start = 0;
    for (const match of text.matchAll(pattern)) {
      const mark = document.createElement("mark");
      mark.textContent = match[0];
      node.append(text.slice(start, match.index), mark);
      start = match.index + match[0].length;
    }
    node.append(text.slice(start));
    return node;
  }

  function result({title, heading, url, text}, pattern) {
    const link = document.createElement("a");
    link.href = url;
    if (title !== heading) link.append(highlighted("small", title, pattern));
    link.append(highlighted("strong", heading, pattern));
    if (text) {
      const start = Math.max(0, text.search(pattern) - 35);
      const end = start + 120;
      const excerpt = (start ? "…" : "") + text.slice(start, end) + (end < text.length ? "…" : "");
      link.append(highlighted("span", excerpt, pattern));
    }
    return link;
  }

  function update() {
    pendingQuery = null;
    renderedQuery = input.value;
    const query = input.value.trim().toLowerCase();
    nav.scrollTop = 0;
    results.replaceChildren();
    results.hidden = true;
    status.textContent = "";
    for (const group of groups) group.hidden = Boolean(query);
    if (!query) return;
    if (!index) {
      status.textContent = "Loading search…";
      if (!loading) load();
      return;
    }

    const terms = query.split(/\s+/);
    const hits = [];
    for (const entry of index) {
      const label = entry.title.toLowerCase();
      const heading = entry.heading.toLowerCase();
      const body = entry.text.toLowerCase();
      const all = label + " " + heading + " " + body;
      if (!terms.every(term => all.includes(term))) continue;
      // Prioritize section titles and intact phrases, then retain reading order.
      const score = (heading.includes(query) ? 4 : 0) +
        (label.includes(query) && !entry.url.includes("#") ? 3 : 0) +
        (body.includes(query) ? 2 : 0);
      hits.push({entry, score});
    }
    if (!hits.length) {
      status.textContent = "No results. Try fewer words or check the spelling.";
      return;
    }
    hits.sort((a, b) => b.score - a.score);
    const escaped = terms.map(term => term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    const pattern = new RegExp(escaped.join("|"), "gi");
    status.textContent = hits.length === 1 ? "1 result" : hits.length + " results";
    results.append(...hits.map(hit => result(hit.entry, pattern)));
    results.hidden = false;
  }

  nav.addEventListener("keydown", event => {
    if (event.isComposing) return;
    if (event.key === "Escape" && input.value) {
      event.preventDefault();
      event.stopPropagation();
      input.value = "";
      update();
      input.focus();
    } else if (event.key === "Enter" && event.target === input) {
      event.preventDefault();
      openFirstResult();
    }
  });
  input.addEventListener("input", update);
  input.addEventListener("blur", () => { pendingQuery = null; });
  // Back/Forward can restore form fields after pageshow without firing input.
  window.addEventListener("pageshow", () => requestAnimationFrame(() => {
    if (input.value !== renderedQuery) update();
  }));
  input.hidden = false;
  if (input.value) update();
})();
