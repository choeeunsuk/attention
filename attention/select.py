"""축마다 이번 주에 읽을 후보를 고른다(앞에서부터 시도할 순서대로)."""
from __future__ import annotations

import random

from . import config
from .secrets import log
from .sources import Candidate, arxiv, kci, openalex
from .store import Paper, norm_title, paper_id


def fetch_classic(ref: str) -> Candidate | None:
    kind, _, ident = ref.partition(":")
    c = openalex.get(ident) if kind == "doi" else arxiv.get(ident)
    if c:
        c.is_classic = True
    return c


def cand_id(c: Candidate) -> str:
    return paper_id(c.doi, c.arxiv_id, c.title)


def _gather(axis: config.Axis, kci_key: str | None) -> list[Candidate]:
    found: list[Candidate] = []
    jobs = [("openalex", q, lambda q: openalex.search(q, axis.year_from)) for q in axis.queries_en]
    # 국내 논문: KCI가 해외 서버(Actions)에서 막혀도 OpenAlex 한국어 검색으로 찾는다
    jobs += [("openalex-ko", q, lambda q: openalex.search(q, axis.year_from, lang="ko")) for q in axis.queries_ko]
    if axis.allow_preprint:
        jobs += [("arxiv", q, lambda q: arxiv.search(q, axis.year_from)) for q in axis.queries_en[:2]]
    if kci_key:
        jobs += [("kci", q, lambda q: kci.search(kci_key, q, axis.year_from)) for q in axis.queries_ko]
    for name, q, fn in jobs:
        try:
            found += fn(q)
        except Exception as e:  # 한 곳이 막혀도 나머지로 계속
            log(f"[후보] {name} '{q}' 실패: {type(e).__name__}: {e}")
    return found


def _ok(c: Candidate, axis: config.Axis) -> bool:
    if not c.title or len(c.abstract or "") < 100:
        return False
    if c.is_preprint and not axis.allow_preprint:
        return False
    return c.year >= axis.year_from


def pick(axis_key: str, existing: list[Paper], *, kci_key: str | None, rng: random.Random) -> list[Candidate]:
    axis = config.AXES[axis_key]
    seen_ids = {p.id for p in existing}
    seen_titles = {norm_title(p.title) for p in existing}
    out: list[Candidate] = []

    def take(c: Candidate) -> None:
        cid, t = cand_id(c), norm_title(c.title)
        if cid in seen_ids or t in seen_titles:
            return
        seen_ids.add(cid)
        seen_titles.add(t)
        out.append(c)

    fresh = [c for c in _gather(axis, kci_key) if _ok(c, axis)]
    rng.shuffle(fresh)
    fresh.sort(key=lambda c: c.pdf_url is None)   # 원문 PDF가 있는 것 먼저(안정 정렬)
    for c in fresh:
        take(c)

    has_classic = any(p.axis == axis_key and p.kind == "본류" for p in existing)
    if not has_classic:
        refs = list(axis.classics)
        rng.shuffle(refs)
        for ref in refs:
            try:
                c = fetch_classic(ref)
            except Exception as e:
                log(f"[후보] 고전 {ref} 실패: {type(e).__name__}: {e}")
                continue
            if c:
                before = len(out)
                take(c)
                if len(out) > before:
                    out.insert(1, out.pop())   # 고전은 두 번째 자리에(첫 후보가 실패하면 시도)
                    break
    return out[: config.CANDIDATES_PER_AXIS]
