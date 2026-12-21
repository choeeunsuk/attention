/* 방법 노트 */
"use strict";

const Notes = (() => {
  let q = "";

  function index() {
    const qq = q.trim().toLowerCase();
    const list = A.notes
      .filter(n => !qq || [n.name, n.one_line, ...(n.aliases || [])].join(" ").toLowerCase().includes(qq))
      .sort((a, b) => a.name.localeCompare(b.name, "ko"));
    const cur = decodeURIComponent(location.hash).replace(/^#n-/, "");
    fill(document.getElementById("note-index"), ...(list.length ? list.map(n =>
      el("li", {}, el("a", { href: `#n-${n.id}`, "aria-current": n.id === cur ? "true" : null }, n.name)))
      : [el("li", { class: "muted" }, A.notes.length ? "맞는 노트가 없어요." : "아직 노트가 없어요.")]));
  }

  function open(id) {
    const n = A.notes.find(x => x.id === id);
    index();
    const box = document.getElementById("note");
    if (!n) { fill(box, el("p", { class: "muted" }, "이 노트를 찾지 못했어요. 왼쪽 목록에서 골라 주세요.")); return; }
    const papers = (n.papers || []).map(pid => A.papers.find(p => p.id === pid)).filter(Boolean);
    fill(box, 
      el("h2", {}, n.name),
      el("p", { class: "one" }, n.one_line),
      (n.aliases || []).length ? el("p", { class: "muted" }, `다른 표기: ${n.aliases.join(", ")}`) : null,
      Object.entries(n.body || {}).filter(([, t]) => t).map(([k, t]) =>
        el("section", {}, el("h3", {}, k), t.split(/\n{2,}/).map(par => el("p", {}, par)))),
      papers.length ? el("section", {}, el("h3", {}, "이 방법이 나온 논문"),
        el("ul", {}, papers.map(p => el("li", {}, el("a", { href: `#p-${p.id}` }, p.title))))) : null);
    if (window.innerWidth < 860) box.scrollIntoView({ block: "start" });
  }

  function init() {
    document.getElementById("n-q").addEventListener("input", e => { q = e.target.value; index(); });
    index();
  }

  return { init, open };
})();
