"""papers/·notes/·concepts.yml·week.yml → docs/data/*.json (사이트가 읽는 파일)."""
from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import yaml

from . import config
from .notes import concept_alias_map, load_notes
from .store import load_all


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def build(root: Path) -> None:
    root = Path(root)
    out = root / "docs" / "data"
    alias = concept_alias_map(root)
    papers = sorted(load_all(root), key=lambda p: (p.read_date, p.id), reverse=True)
    rows = []
    for p in papers:
        d = asdict(p)
        d["concepts"] = list(dict.fromkeys(alias.get(c, c) for c in p.concepts))
        rows.append(d)
    _write(out / "papers.json", rows)

    notes = load_notes(root)
    _write(out / "notes.json", notes)

    count = Counter(c for r in rows for c in r["concepts"])
    nodes = [{"id": f"axis-{k}", "label": a.name, "type": "axis", "axis": k} for k, a in config.AXES.items()]
    links = []
    for r in rows:
        nodes.append({"id": r["id"], "label": r["title"], "type": "paper", "axis": r["axis"]})
        links.append({"source": r["id"], "target": f"axis-{r['axis']}", "type": "axis"})
        for c in r["concepts"]:
            if count[c] >= 2:
                links.append({"source": r["id"], "target": f"c-{c}", "type": "concept"})
    nodes += [{"id": f"c-{c}", "label": c, "type": "concept", "papers": n} for c, n in count.items() if n >= 2]
    _write(out / "graph.json", {"nodes": nodes, "links": links})

    wf = root / "week.yml"
    week = yaml.safe_load(wf.read_text(encoding="utf-8")) if wf.exists() else {"week": "", "lines": [], "paper_ids": []}
    _write(out / "week.json", week)
    _write(out / "meta.json", {"papers": len(rows), "notes": len(notes),
                               "updated": max((p.read_date for p in papers), default="")})


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("."))
    print("빌드 끝")
