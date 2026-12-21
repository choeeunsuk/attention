"""방법 노트(notes/<id>.md)와 개념 묶음(concepts.yml)."""
from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from . import config
from .secrets import log
from .store import _clean
from .summarize import BETAS, SYSTEM, MethodRef, SummaryError

NOTE_SECTIONS = ["쉬운 설명", "교육 연구에서는", "읽을 때 주의할 점"]


class NoteBody(BaseModel):
    easy: str
    in_research: str
    caution: str
    aliases: list[str] = Field(default_factory=list)


def slug(s: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-") or "note"


def _path(root: Path, nid: str) -> Path:
    return Path(root) / "notes" / f"{nid}.md"


def write_note(root: Path, nid: str, name: str, one_line: str, aliases: list[str], papers: list[str],
               body: dict[str, str]) -> Path:
    p = _path(root, nid)
    p.parent.mkdir(parents=True, exist_ok=True)
    head = yaml.safe_dump({"id": nid, "name": name, "one_line": one_line, "aliases": aliases, "papers": papers},
                          allow_unicode=True, sort_keys=False)
    parts = ["---", head.rstrip("\n"), "---", ""]
    for k in NOTE_SECTIONS:
        parts += [f"## {k}", "", body.get(k, "").strip(), ""]
    p.write_text("\n".join(parts), encoding="utf-8", newline="\n")
    return p


def read_note(path: Path) -> dict:
    text = _clean(Path(path).read_text(encoding="utf-8"))
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError(f"머리말이 없는 노트 파일: {path}")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict) or "id" not in meta or "name" not in meta:
        raise ValueError(f"id·name이 없는 노트 파일: {path}")
    body, cur, buf = {}, None, []
    for line in m.group(2).split("\n") + ["## _end"]:
        h = re.match(r"^## (.+)$", line)
        if h:
            if cur:
                body[cur] = "\n".join(buf).strip()
            cur, buf = h.group(1).strip(), []
        else:
            buf.append(line)
    meta["body"] = body
    return meta


def load_notes(root: Path) -> list[dict]:
    d = Path(root) / "notes"
    out = []
    for f in sorted(d.glob("*.md")) if d.exists() else []:
        try:
            out.append(read_note(f))
        except Exception as e:
            log(f"[노트 파일] {f.name} 건너뜀: {type(e).__name__}: {e}")
    return out


def _write_body(m: MethodRef, client) -> NoteBody:
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    ask = (f"연구방법 노트를 써 주세요: «{m.name}»({m.id}) — {m.one_line}\n"
           "easy: 처음 보는 사람도 따라오게 3~6문장. in_research: 교육 연구에서 어떻게 쓰이는지 예시 2~4문장. "
           "caution: 논문을 읽을 때 주의할 점 2~4문장. aliases: 논문 요약에 나올 수 있는 다른 한국어·영어 표기 1~4개. "
           "숫자 예시는 직접 검산할 수 있는 것만 써요.")
    resp = client.beta.messages.parse(
        model=config.MODEL, max_tokens=8000, betas=BETAS, fallbacks="default",
        output_config={"effort": "medium"}, system=SYSTEM,
        messages=[{"role": "user", "content": ask}], output_format=NoteBody)
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise SummaryError(f"노트 작성 실패: {resp.stop_reason}")
    return resp.parsed_output


def ensure_notes(root: Path, methods: list[MethodRef], paper_id: str, *, client=None) -> list[str]:
    new = []
    for m in methods:
        nid = slug(m.id)
        p = _path(root, nid)
        if p.exists():
            n = read_note(p)
            if paper_id not in n["papers"]:
                write_note(root, nid, n["name"], n["one_line"], n["aliases"], n["papers"] + [paper_id], n["body"])
            continue
        b = _write_body(m, client)
        write_note(root, nid, m.name, m.one_line, b.aliases, [paper_id],
                   dict(zip(NOTE_SECTIONS, [b.easy, b.in_research, b.caution])))
        new.append(nid)
    return new


def _concepts_file(root: Path) -> Path:
    return Path(root) / "concepts.yml"


def load_concepts(root: Path) -> dict[str, list[str]]:
    f = _concepts_file(root)
    return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.exists() else {}


def update_concepts(root: Path, concepts: list[str]) -> None:
    data = load_concepts(root)
    alias = concept_alias_map(root)
    changed = False
    for c in concepts:
        if c not in data and c not in alias:
            data[c] = []
            changed = True
    if changed or not _concepts_file(root).exists():
        _concepts_file(root).write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                                        encoding="utf-8", newline="\n")


def concept_alias_map(root: Path) -> dict[str, str]:
    """원래 표기 → 대표 개념. 사람이 concepts.yml에서 표기를 옮겨 묶을 수 있다."""
    out = {}
    for canon, aliases in load_concepts(root).items():
        for a in aliases or []:
            out[a] = canon
    return out
