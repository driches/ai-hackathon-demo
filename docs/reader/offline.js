const search = document.querySelector("nav input");
const guideTitle = document.title;
const links = [...document.querySelectorAll("nav section a")];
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
  const heading = current.querySelector("h1").textContent;
  document.title = heading === guideTitle ? guideTitle : heading + " · " + guideTitle;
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
showPage();
