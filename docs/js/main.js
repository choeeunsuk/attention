/* 어텐션: 데이터 불러오기, 탭, 해시 주소, 머리의 주별 지도 */
"use strict";

const AXES = {
  "1": { name: "생성형 AI 교육", short: "생성형 AI", color: "var(--a1)", hex: "#6D28D9" },
  "2": { name: "바이브코딩", short: "바이브코딩", color: "var(--a2)", hex: "#0F766E" },
  "3": { name: "정보교육", short: "정보교육", color: "var(--a3)", hex: "#1D4ED8" },
  "4": { name: "AI 에이전트·LLM 작동 원리", short: "LLM 원리", color: "var(--a4)", hex: "#A64B00" },
};

const A = { papers: [], notes: [], graph: { nodes: [], links: [] }, week: null, meta: {} };

function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "style") n.style.cssText = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false) n.append(c.nodeType ? c : String(c));
  return n;
}

/* 배열·null이 섞인 자식을 한 번에 넣는다 */
function fill(box, ...kids) {
  box.replaceChildren(...kids.flat(Infinity).filter(c => c != null && c !== false));
}

async function getJSON(name, fallback) {
  try {
    const r = await fetch(`data/${name}.json`, { cache: "no-cache" });
    if (!r.ok) return fallback;
    return await r.json();
  } catch { return fallback; }
}

/* ISO 주: "2027-W02" */
function isoWeek(dateStr) {
  const d = new Date(dateStr + "T00:00:00Z");
  if (isNaN(d)) return "";
  const day = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - day);
  const y = d.getUTCFullYear();
  const w = Math.ceil(((d - Date.UTC(y, 0, 1)) / 864e5 + 1) / 7);
  return `${y}-W${String(w).padStart(2, "0")}`;
}

function recentWeeks(n) {
  const out = [];
  const d = new Date();
  for (let i = n - 1; i >= 0; i--) {
    const t = new Date(d.getTime() - i * 7 * 864e5);
    out.push(isoWeek(t.toISOString().slice(0, 10)));
  }
  return out;
}

function drawHeat() {
  const box = document.getElementById("heat");
  const weeks = recentWeeks(12);
  const count = {};
  for (const p of A.papers) {
    const k = `${p.axis}|${isoWeek(p.read_date)}`;
    count[k] = (count[k] || 0) + 1;
  }
  const parts = [];
  const desc = [];
  for (const [key, ax] of Object.entries(AXES)) {
    parts.push(el("span", { class: "row-label", style: `color:${ax.color}` }, ax.short));
    let total = 0;
    for (const w of weeks) {
      const c = count[`${key}|${w}`] || 0;
      total += c;
      const alpha = c === 0 ? 0 : c === 1 ? 0.55 : 1;
      parts.push(el("span", {
        class: "cell", title: `${ax.short}, ${w}: ${c}편`,
        style: c ? `background:${ax.hex}${Math.round(alpha * 255).toString(16).padStart(2, "0")}` : "",
      }));
    }
    desc.push(`${ax.short} ${total}편`);
  }
  box.replaceChildren(...parts);
  box.setAttribute("aria-label", `최근 12주 동안 축마다 읽은 논문 수: ${desc.join(", ")}`);
}

function drawWeek() {
  const w = A.week;
  if (!w || !w.lines || !w.lines.length) return;
  const box = document.getElementById("week");
  document.getElementById("week-title").textContent = `${w.week.replace("-W", "년 ")}주에 어텐이 읽은 것`;
  document.getElementById("week-lines").replaceChildren(...w.lines.map((line, i) => {
    const id = (w.paper_ids || [])[i];
    return el("li", {}, id ? el("a", { href: `#p-${id}`, style: "color:inherit" }, line) : line);
  }));
  box.hidden = false;
}

/* 탭 */
function showView(name, push) {
  for (const b of document.querySelectorAll(".tabs button")) {
    const on = b.dataset.view === name;
    b.setAttribute("aria-selected", on);
    b.tabIndex = on ? 0 : -1;
  }
  for (const v of document.querySelectorAll(".view")) v.hidden = v.id !== `view-${name}`;
  if (name === "graph") Graph.show();
  if (push && location.hash !== `#${name}`) history.replaceState(null, "", `#${name}`);
}

function route() {
  const h = decodeURIComponent(location.hash.slice(1));
  const dlg = document.getElementById("detail");
  if (!h.startsWith("p-") && dlg.open) dlg.close();
  if (h.startsWith("p-")) {
    const p = A.papers.find(x => x.id === h.slice(2));
    if (p) { showView("papers"); List.open(p); return; }
  }
  if (h.startsWith("n-")) { showView("notes"); Notes.open(h.slice(2)); return; }
  if (["papers", "graph", "notes"].includes(h)) { showView(h); return; }
  showView("papers");
}

function setupTabs() {
  const tabs = [...document.querySelectorAll(".tabs button")];
  tabs.forEach((b, i) => {
    b.addEventListener("click", () => showView(b.dataset.view, true));
    b.addEventListener("keydown", e => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      const t = tabs[(i + d + tabs.length) % tabs.length];
      t.focus(); t.click();
    });
  });
}

async function boot() {
  setupTabs();
  [A.papers, A.notes, A.graph, A.week, A.meta] = await Promise.all([
    getJSON("papers", []), getJSON("notes", []), getJSON("graph", { nodes: [], links: [] }),
    getJSON("week", null), getJSON("meta", {}),
  ]);
  if (A.meta.updated) {
    document.getElementById("updated").textContent =
      `마지막으로 읽은 날 ${A.meta.updated}, 논문 ${A.papers.length}편, 방법 노트 ${A.notes.length}개`;
  }
  drawHeat();
  drawWeek();
  List.init();
  Notes.init();
  Graph.init();
  route();
  window.addEventListener("hashchange", route);
}

document.addEventListener("DOMContentLoaded", boot);
