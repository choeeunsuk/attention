"""논문 파일(papers/<id>.md) 읽고 쓰기. 머리말(YAML) + 제목별 본문."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from .secrets import log

SECTION_KEYS = ["연구 목적", "이론적 배경", "방법", "결과", "시사점", "확장"]
TABLE_HEADING = "결과 표"


@dataclass
class Paper:
    id: str
    title: str
    authors: str
    venue: str
    year: int
    doi: str | None
    url: str
    axis: str
    kind: str
    read_scope: str
    checked: str
    read_date: str
    keywords: list[str] = field(default_factory=list)
    concepts: list[str] = field(default_factory=list)
    methods: list[str] = field(default_factory=list)
    sections: dict[str, str] = field(default_factory=dict)
    result_table: list[str] = field(default_factory=list)
    unverified: list[str] = field(default_factory=list)


_BODY_FIELDS = {"sections", "result_table"}


def _slug(s: str) -> str:
    s = re.sub(r"[^0-9a-z가-힣]+", "-", s.lower())
    return s.strip("-")


def paper_id(doi: str | None, arxiv_id: str | None, title: str) -> str:
    if doi:
        d = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi.strip(), flags=re.I)
        return "doi-" + _slug(d)
    if arxiv_id:
        return "arxiv-" + _slug(re.sub(r"v\d+$", "", arxiv_id.strip()))
    return "title-" + _slug(title)[:80]


def norm_title(title: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", (title or "").lower())


def _dump(p: Paper) -> str:
    meta = {f.name: getattr(p, f.name) for f in fields(Paper) if f.name not in _BODY_FIELDS}
    head = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False)
    parts = ["---", head.rstrip("\n"), "---", ""]
    for k in SECTION_KEYS:
        parts += [f"## {k}", "", p.sections.get(k, "").strip(), ""]
    parts += [f"## {TABLE_HEADING}", ""] + list(p.result_table) + [""]
    return "\n".join(parts)


def _clean(text: str) -> str:
    """손으로 고친 파일: BOM과 CRLF를 걷어 낸다."""
    return text.lstrip("\ufeff").replace("\r\n", "\n")


def read_paper(path: Path) -> Paper:
    text = _clean(Path(path).read_text(encoding="utf-8"))
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError(f"머리말이 없는 논문 파일: {path}")
    meta = yaml.safe_load(m.group(1)) or {}
    sections: dict[str, str] = {}
    table: list[str] = []
    current = None
    buf: list[str] = []

    def flush():
        if current is None:
            return
        if current == TABLE_HEADING:
            table.extend(line for line in buf if line.strip())
        else:
            sections[current] = "\n".join(buf).strip()

    for line in m.group(2).split("\n"):
        h = re.match(r"^## (.+)$", line)
        if h:
            flush()
            current, buf = h.group(1).strip(), []
        else:
            buf.append(line)
    flush()
    known = {f.name for f in fields(Paper)} - _BODY_FIELDS
    return Paper(**{k: v for k, v in meta.items() if k in known}, sections=sections, result_table=table)


def write_paper(root: Path, p: Paper) -> Path:
    path = Path(root) / "papers" / f"{p.id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    path.write_text(_dump(p), encoding="utf-8", newline="\n")
    return path


def load_all(root: Path) -> list[Paper]:
    d = Path(root) / "papers"
    out = []
    for f in sorted(d.glob("*.md")) if d.exists() else []:
        try:
            out.append(read_paper(f))
        except Exception as e:   # 깨진 파일 하나 때문에 전체가 멈추지 않게
            log(f"[논문 파일] {f.name} 건너뜀: {type(e).__name__}: {e}")
    return out
