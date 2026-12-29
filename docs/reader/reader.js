const rail = document.querySelector("aside");
const menu = document.querySelector("#menu");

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
rail.addEventListener("click", event => {
  if (event.target.closest("a")) toggleMenu(false);
});

for (const table of document.querySelectorAll("table")) {
  const wrap = document.createElement("div");
  wrap.className = "table";
  table.replaceWith(wrap);
  wrap.append(table);
}
const formats = {sh:"Terminal", powershell:"PowerShell", python:"Python", json:"JSON", dotenv:".env", text:"Output"};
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
    large.parentElement.scrollTo(0, 0);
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
