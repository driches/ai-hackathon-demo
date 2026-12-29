const rail = document.querySelector("aside");
const menu = document.querySelector("#menu");
const search = document.querySelector("nav input");
const links = [...document.querySelectorAll("nav a")];

function toggleMenu(open) {
  rail.classList.toggle("open", open);
  menu.setAttribute("aria-expanded", String(open));
  menu.textContent = open ? "Close" : "Contents";
}
menu.onclick = () => toggleMenu(!rail.classList.contains("open"));
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && rail.classList.contains("open")) {
    toggleMenu(false);
    menu.focus();
  }
});
search.oninput = () => {
  const term = search.value.toLowerCase().trim();
  for (const a of links) a.hidden = !a.textContent.toLowerCase().includes(term);
  for (const group of rail.querySelectorAll("section")) {
    group.hidden = !group.querySelector("a:not([hidden])");
  }
  document.querySelector("#empty").hidden = links.some(a => !a.hidden);
};

// Each history entry has its own reading position, even for repeat visits.
const positions = new Map();
let nextEntry = 0;
history.scrollRestoration = "manual";
window.addEventListener("scroll", () => {
  const entry = history.state?.guideEntry;
  if (entry !== undefined) positions.set(entry, window.scrollY);
});

function showPage() {
  if (history.state?.guideEntry === undefined) {
    history.replaceState({guideEntry: ++nextEntry}, "");
  }
  nextEntry = Math.max(nextEntry, history.state.guideEntry);
  const saved = positions.get(history.state.guideEntry);
  const id = location.hash.slice(1) || "welcome";
  const target = document.getElementById(id);
  const current = target?.closest("article") || document.querySelector("#welcome");
  document.querySelectorAll("article").forEach(a => a.hidden = a !== current);
  document.title = current.querySelector("h1").textContent + " · NASA document Q&A";
  toggleMenu(false);
  search.value = "";
  search.oninput();
  for (const a of links) {
    if (a.hash.slice(1) === current.id) {
      a.setAttribute("aria-current", "page");
      a.scrollIntoView({block:"nearest"});
    } else a.removeAttribute("aria-current");
  }
  current.focus({preventScroll:true});
  if (saved !== undefined) window.scrollTo(0, saved);
  else if (target && target !== current) target.scrollIntoView();
  else window.scrollTo(0, 0);
}
window.addEventListener("hashchange", showPage);
rail.addEventListener("click", event => {
  if (event.target.closest("a")?.hash === location.hash) {
    positions.delete(history.state.guideEntry);
    showPage();
  }
});

for (const table of document.querySelectorAll("table")) {
  const wrap = document.createElement("div");
  wrap.className = "table";
  table.replaceWith(wrap);
  wrap.append(table);
}
const formats = {sh:"Terminal", python:"Python", json:"JSON", dotenv:".env", text:"Output"};
for (const code of document.querySelectorAll("pre > code")) {
  const pre = code.parentElement;
  const box = document.createElement("div");
  box.className = "snippet";
  const bar = document.createElement("div");
  bar.className = "bar";
  bar.textContent = formats[code.className.replace("language-", "")] || "Example";
  const copy = document.createElement("button");
  copy.textContent = "Copy";
  copy.setAttribute("aria-live","polite");
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(code.textContent.trimEnd());
      copy.textContent = "Copied";
    } catch {
      window.getSelection().selectAllChildren(code);
      copy.textContent = "Selected · Copy manually";
    }
    setTimeout(() => copy.textContent = "Copy", 2200);
  };
  bar.append(copy);
  pre.replaceWith(box);
  box.append(bar, pre);
}
const viewer = document.querySelector("dialog");
document.querySelector("#close").onclick = () => viewer.close();
for (const image of document.querySelectorAll(".plate")) {
  const button = document.createElement("button");
  button.className = "figure";
  button.setAttribute("aria-label", "Enlarge diagram. " + image.alt);
  image.replaceWith(button);
  button.append(image);
  button.onclick = () => {
    const large = viewer.querySelector("img");
    large.src = image.src;
    large.alt = image.alt;
    viewer.showModal();
    large.parentElement.scrollLeft = 0;
  };
}
for (const img of document.querySelectorAll(".art")) img.parentElement.classList.add("cover");

// Reveal the explanation only after readers have had a chance to choose.
const explanation = document.querySelector("#welcome blockquote + blockquote + p + p");
if (explanation) {
  const solution = document.createElement("details");
  const title = document.createElement("summary");
  title.textContent = "Check your answer";
  explanation.replaceWith(solution);
  solution.append(title, explanation);
}
showPage();
