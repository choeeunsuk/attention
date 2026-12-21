/* 읽은 논문: 거르기, 목록, 상세 창 */
"use strict";

const List = (() => {
  const S = { q: "", axes: new Set(), year: "", scope: "", kind: "", sort: "read" };
  let termIndex = [];   // [{re, id}] 노트 이름·별칭

  /* 바깥 링크는 http(s)만 */
  function safeUrl(u) { return /^https?:\/\//i.test(u || "") ? u : null; }

  function escRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

  function buildTerms() {
    termIndex = [];
    for (const n of A.notes) {
      for (const t of [n.name, ...(n.aliases || [])]) {
        if (t && t.length >= 2) termIndex.push({ t, id: n.id });
      }
    }
    termIndex.sort((a, b) => b.t.length - a.t.length);
  }

  /* 노트 용어가 처음 나오는 곳에만 링크를 건다(한 논문 안에서 한 번) */
  function linkTerms(text, used) {
    const frag = document.createDocumentFragment();
    let rest = text;
    while (rest) {
      let best = null;
      for (const x of termIndex) {
        if (used.has(x.id)) continue;
        const i = rest.indexOf(x.t);
        if (i >= 0 && (!best || i < best.i)) best = { i, x };
      }
      if (!best) { frag.append(rest); break; }
      frag.append(rest.slice(0, best.i));
      frag.append(el("a", { class: "term", href: `#n-${best.x.id}`, title: "방법 노트 열기" }, best.x.t));
      used.add(best.x.id);
      rest = rest.slice(best.i + best.x.t.length);
    }
    return frag;
  }

  function hay(p) {
    return [p.title, authorList(p).join(" "), p.venue, p.keywords.join(" "), p.concepts.join(" "),
      Object.values(p.sections || {}).join(" ")].join(" ").toLowerCase();
  }

  function filtered() {
    const q = S.q.trim().toLowerCase();
    let out = A.papers.filter(p =>
      (!S.axes.size || S.axes.has(p.axis)) &&
      (!S.year || String(p.year) === S.year) &&
      (!S.scope || p.read_scope === S.scope) &&
      (!S.kind || p.kind === S.kind) &&
      (!q || hay(p).includes(q)));
    if (S.sort === "year") out = out.slice().sort((a, b) => (b.year || 0) - (a.year || 0));
    if (S.sort === "title") out = out.slice().sort((a, b) => a.title.localeCompare(b.title, "ko"));
    return out;
  }

  function authorList(p) {
    const a = p.authors;
    if (Array.isArray(a)) return a;
    const s = String(a || "");
    return s.split(s.includes(";") ? /\s*;\s*/ : /\s*,\s*/).filter(Boolean);
  }

  function authorsShort(p) {
    const a = authorList(p);
    if (!a.length) return "저자 미상";
    return a.length > 3 ? `${a.slice(0, 3).join(", ")} 외 ${a.length - 3}명` : a.join(", ");
  }

  function row(p) {
    const ax = AXES[p.axis] || AXES["1"];
    return el("li", { class: "paper", style: `--c:${ax.color}` },
      el("button", { type: "button", onclick: () => { location.hash = `p-${p.id}`; } },
        el("span", { class: "p-bar", "aria-hidden": "true" }),
        el("span", {},
          el("span", { class: "p-title" }, p.title),
          el("span", { class: "p-meta" }, `${authorsShort(p)}, ${p.venue || "출처 미상"}, ${p.year || ""}`)),
        el("span", { class: "p-tags" },
          el("span", { class: "tag axis" }, ax.short),
          el("span", { class: `tag scope-${p.read_scope}` }, p.read_scope),
          p.kind === "본류" ? el("span", { class: "tag" }, "본류") : null)));
  }

  function render() {
    const list = filtered();
    fill(document.getElementById("papers"), ...list.map(row));
    const st = document.getElementById("status");
    if (!A.papers.length) st.textContent = "아직 읽은 논문이 없어요. 어텐이 토요일 새벽에 첫 논문을 읽어요.";
    else if (!list.length) st.textContent = "조건에 맞는 논문이 없어요. 거르기를 줄여 보세요.";
    else st.textContent = `${A.papers.length}편 중 ${list.length}편`;
  }

  function init() {
    buildTerms();
    const chips = document.getElementById("axis-chips");
    for (const [k, ax] of Object.entries(AXES)) {
      chips.append(el("button", {
        type: "button", "aria-pressed": "false", style: `--c:${ax.color}`,
        onclick: e => {
          S.axes.has(k) ? S.axes.delete(k) : S.axes.add(k);
          e.currentTarget.setAttribute("aria-pressed", S.axes.has(k));
          render();
        },
      }, ax.name));
    }
    const ys = [...new Set(A.papers.map(p => p.year).filter(Boolean))].sort((a, b) => b - a);
    document.getElementById("f-year").append(...ys.map(y => el("option", { value: y }, `${y}년`)));
    document.getElementById("q").addEventListener("input", e => { S.q = e.target.value; render(); });
    for (const [id, key] of [["f-year", "year"], ["f-scope", "scope"], ["f-kind", "kind"], ["f-sort", "sort"]]) {
      document.getElementById(id).addEventListener("change", e => { S[key] = e.target.value; render(); });
    }
    const dlg = document.getElementById("detail");
    dlg.addEventListener("click", e => { if (e.target === dlg || e.target.closest("[data-close]")) dlg.close(); });
    dlg.addEventListener("close", () => {
      if (location.hash.startsWith("#p-")) history.replaceState(null, "", location.pathname + location.search);
    });
    render();
  }

  function table(rows, flagged) {
    const cells = r => r.trim().replace(/^\||\|$/g, "").split("|").map(s => s.trim());
    const body = rows.filter(r => !/^\s*\|?\s*:?-{2,}/.test(r));
    if (!body.length) return null;
    const [head, ...rest] = body;
    return el("table", { class: "res" },
      el("thead", {}, el("tr", {}, cells(head).map(c => el("th", { scope: "col" }, c)))),
      el("tbody", {}, rest.map(r => el("tr", { class: flagged.has(r) ? "flag" : null },
        cells(r).map(c => el("td", {}, c)),
        flagged.has(r) ? el("td", {}, el("span", { class: "unverified" }, "확인 필요")) : null))));
  }

  function open(p) {
    const ax = AXES[p.axis] || AXES["1"];
    const flagged = new Set(p.unverified || []);
    const used = new Set();
    const secs = Object.entries(p.sections || {}).filter(([, t]) => t && t.trim()).map(([k, t]) => {
      const head = k === "확장" ? (p.axis === "4" ? "중3 정보 수업에서 가르치는 법" : "내 연구·수업으로 넓히기") : k;
      return el("section", { class: "d-sec" },
        el("h3", {}, head, flagged.has(k) ? el("span", { class: "unverified", title: "요약 속 숫자 가운데 원문에서 찾지 못한 것이 있어요" }, "확인 필요") : null),
        t.split(/\n{2,}/).map(par => el("p", {}, linkTerms(par, used))));
    });
    const tbl = (p.result_table || []).length ? table(p.result_table, flagged) : null;
    const links = [];
    if (p.doi) links.push(el("a", { href: `https://doi.org/${p.doi}`, target: "_blank", rel: "noopener" }, "원문 보기(DOI)"));
    else if (safeUrl(p.url)) links.push(el("a", { href: safeUrl(p.url), target: "_blank", rel: "noopener" }, "원문 보기"));
    links.push(el("a", { href: "#graph", onclick: () => { document.getElementById("detail").close(); setTimeout(() => Graph.focus(p.id), 50); } }, "연결망에서 보기"));
    fill(document.getElementById("d-body"), 
      el("div", { style: `--c:${ax.color}` },
        el("span", { class: "d-axis" }, `${ax.name}${p.kind === "본류" ? ", 본류" : ""}`),
        el("h2", { class: "d-title", id: "d-title" }, p.title),
        el("p", { class: "d-meta" }, `${authorList(p).join(", ") || "저자 미상"}. ${p.venue || ""} ${p.year || ""}.`),
        el("p", { class: "d-check" }, `읽은 범위: ${p.read_scope}. ${p.checked}`),
        p.concepts.length ? el("p", { class: "d-meta" }, `개념: ${p.concepts.join(", ")}`) : null,
        secs,
        tbl ? el("section", { class: "d-sec" }, el("h3", {}, "핵심 결과"), tbl) : null,
        el("p", { class: "d-links" }, links)));
    const dlg = document.getElementById("detail");
    if (!dlg.open) dlg.showModal();
    dlg.scrollTop = 0;
  }

  return { init, open, render };
})();
