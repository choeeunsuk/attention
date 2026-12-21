/* 연결망: 축·논문·개념을 d3 힘 배치로 그린다 */
"use strict";

const Graph = (() => {
  let svg, root, zoom, sim, nodeSel, ready = false, built = false, pendingFocus = null;
  const W = 900, H = 560;

  function color(d) {
    if (d.type === "concept") return "#5B6478";
    return (AXES[d.axis] || AXES["1"]).hex;
  }
  function radius(d) {
    if (d.type === "axis") return 22;
    if (d.type === "concept") return 5 + Math.min(10, (d.papers || 2) * 1.5);
    return 7;
  }

  function side(d) {
    const box = document.getElementById("g-side");
    const linked = A.graph.links
      .filter(l => idOf(l.source) === d.id || idOf(l.target) === d.id)
      .map(l => (idOf(l.source) === d.id ? idOf(l.target) : idOf(l.source)));
    const byId = Object.fromEntries(A.graph.nodes.map(n => [n.id, n]));
    if (d.type === "paper") {
      const p = A.papers.find(x => x.id === d.id);
      fill(box, 
        el("h3", {}, d.label),
        p ? el("p", { class: "muted" }, `${(AXES[p.axis] || {}).name}, ${p.year || ""}, ${p.read_scope}`) : null,
        el("p", {}, linked.filter(x => x.startsWith("c-")).length
          ? `이어진 개념: ${linked.filter(x => x.startsWith("c-")).map(x => byId[x].label).join(", ")}` : "다른 논문과 겹치는 개념이 아직 없어요."),
        el("p", {}, el("a", { href: `#p-${d.id}` }, "요약 읽기")));
    } else {
      const ps = linked.map(x => byId[x]).filter(n => n && n.type === "paper");
      fill(box, 
        el("h3", {}, d.label),
        el("p", { class: "muted" }, d.type === "axis" ? `이 축에서 읽은 논문 ${ps.length}편` : `이 개념이 나온 논문 ${ps.length}편`),
        el("ul", {}, ps.map(n => el("li", {}, el("a", { href: `#p-${n.id}` }, n.label)))));
    }
  }

  function idOf(x) { return typeof x === "object" ? x.id : x; }

  function highlight(id) {
    if (!nodeSel) return;
    const near = new Set([id]);
    for (const l of A.graph.links) {
      if (idOf(l.source) === id) near.add(idOf(l.target));
      if (idOf(l.target) === id) near.add(idOf(l.source));
    }
    nodeSel.attr("opacity", d => (!id || near.has(d.id) ? 1 : 0.18));
    root.selectAll("line").attr("stroke-opacity", l => (!id || idOf(l.source) === id || idOf(l.target) === id ? 0.7 : 0.06));
  }

  function build() {
    built = true;
    svg = d3.select("#graph").attr("viewBox", [0, 0, W, H]);
    root = svg.append("g");
    zoom = d3.zoom().scaleExtent([0.3, 4]).on("zoom", e => root.attr("transform", e.transform));
    svg.call(zoom);
    const nodes = A.graph.nodes.map(d => ({ ...d }));
    const links = A.graph.links.map(d => ({ ...d }));
    if (!nodes.some(n => n.type === "paper")) {
      svg.append("text").attr("x", W / 2).attr("y", H / 2).attr("text-anchor", "middle")
        .attr("fill", "#3E4A63").attr("font-size", 18).text("논문을 읽으면 여기에 연결망이 생겨요.");
    }
    const axisPos = { "1": [0.25, 0.28], "2": [0.75, 0.28], "3": [0.25, 0.75], "4": [0.75, 0.75] };
    for (const n of nodes) if (n.type === "axis") { n.fx = axisPos[n.axis][0] * W; n.fy = axisPos[n.axis][1] * H; }
    sim = d3.forceSimulation(nodes)
      .force("link", d3.forceLink(links).id(d => d.id).distance(l => (l.type === "axis" ? 70 : 110)).strength(l => (l.type === "axis" ? 0.6 : 0.15)))
      .force("charge", d3.forceManyBody().strength(-120))
      .force("collide", d3.forceCollide(d => radius(d) + 4))
      .force("x", d3.forceX(W / 2).strength(0.02)).force("y", d3.forceY(H / 2).strength(0.02));
    const line = root.append("g").attr("stroke", "#8A93A6").selectAll("line").data(links).join("line")
      .attr("stroke-opacity", 0.7).attr("stroke-width", l => (l.type === "axis" ? 1.5 : 1))
      .attr("stroke-dasharray", l => (l.type === "concept" ? "3 3" : null));
    nodeSel = root.append("g").selectAll("g").data(nodes).join("g")
      .attr("tabindex", 0).attr("role", "button")
      .attr("aria-label", d => `${d.type === "axis" ? "축" : d.type === "concept" ? "개념" : "논문"}: ${d.label}`)
      .style("cursor", "pointer")
      .on("click", (e, d) => { side(d); highlight(d.id); })
      .on("keydown", (e, d) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); side(d); highlight(d.id); } })
      .call(d3.drag()
        .on("start", (e, d) => { if (!e.active) sim.alphaTarget(0.2).restart(); if (d.type !== "axis") { d.fx = d.x; d.fy = d.y; } })
        .on("drag", (e, d) => { if (d.type !== "axis") { d.fx = e.x; d.fy = e.y; } })
        .on("end", (e, d) => { if (!e.active) sim.alphaTarget(0); if (d.type !== "axis") { d.fx = null; d.fy = null; } }));
    nodeSel.append("circle").attr("r", radius)
      .attr("fill", d => (d.type === "concept" ? "#FFFFFF" : color(d)))
      .attr("stroke", color).attr("stroke-width", d => (d.type === "concept" ? 2 : 0));
    nodeSel.append("title").text(d => d.label);
    nodeSel.filter(d => d.type !== "paper").append("text")
      .attr("class", d => `node-label ${d.type}`).attr("text-anchor", "middle")
      .attr("dy", d => (d.type === "axis" ? -radius(d) - 8 : -radius(d) - 5))
      .attr("fill", d => (d.type === "axis" ? color(d) : "#14213D"))
      .attr("paint-order", "stroke").attr("stroke", "#FFFFFF").attr("stroke-width", 4)
      .text(d => (d.type === "axis" ? (AXES[d.axis] || {}).short : d.label));
    sim.on("tick", () => {
      line.attr("x1", d => d.source.x).attr("y1", d => d.source.y).attr("x2", d => d.target.x).attr("y2", d => d.target.y);
      nodeSel.attr("transform", d => `translate(${d.x},${d.y})`);
    });
    svg.on("click", e => { if (e.target === svg.node()) highlight(null); });
    ready = true;
    if (pendingFocus) { const f = pendingFocus; pendingFocus = null; setTimeout(() => focus(f), 600); }
  }

  function focus(id) {
    location.hash = "graph";
    if (!ready) { pendingFocus = id; return; }
    const d = nodeSel.data().find(n => n.id === id || n.label === id);
    if (!d) return;
    side(d); highlight(d.id);
    svg.transition().duration(500).call(zoom.transform, d3.zoomIdentity.translate(W / 2 - d.x * 1.6, H / 2 - d.y * 1.6).scale(1.6));
  }

  function init() {
    const legend = document.getElementById("legend");
    fill(legend, 
      ...Object.values(AXES).map(a => el("span", {}, el("i", { style: `background:${a.hex}` }), a.short)),
      el("span", {}, el("i", { style: "background:#fff;border:2px solid #5B6478" }), "개념(두 편 이상)"));
    fill(document.getElementById("g-list"), ...A.graph.nodes.filter(n => n.type !== "axis").map(n => el("option", { value: n.label })));
    document.getElementById("g-q").addEventListener("change", e => focus(e.target.value));
    document.getElementById("z-in").addEventListener("click", () => svg && svg.transition().call(zoom.scaleBy, 1.4));
    document.getElementById("z-out").addEventListener("click", () => svg && svg.transition().call(zoom.scaleBy, 1 / 1.4));
    document.getElementById("z-fit").addEventListener("click", () => { if (svg) { svg.transition().call(zoom.transform, d3.zoomIdentity); highlight(null); } });
    // 글로 보기
    const byId = Object.fromEntries(A.graph.nodes.map(n => [n.id, n]));
    const concepts = A.graph.nodes.filter(n => n.type === "concept").sort((a, b) => b.papers - a.papers);
    fill(document.getElementById("graph-text"), concepts.length
      ? el("ul", {}, concepts.map(c => el("li", {}, el("strong", {}, c.label), `: `,
        A.graph.links.filter(l => l.target === c.id).map(l => byId[l.source].label).join(" / "))))
      : el("p", { class: "muted" }, "두 편 이상에 함께 나온 개념이 아직 없어요."));
  }

  function show() { if (!built && window.d3) build(); }

  return { init, show, focus };
})();
