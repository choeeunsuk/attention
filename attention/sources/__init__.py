"""논문 후보를 찾는 곳들(OpenAlex·arXiv·KCI)이 함께 쓰는 형식."""
from __future__ import annotations

from dataclasses import dataclass

UA = {"User-Agent": "Mozilla/5.0 (attention-secondbrain)"}


@dataclass
class Candidate:
    title: str
    authors: str
    venue: str
    year: int
    doi: str | None
    arxiv_id: str | None
    url: str
    abstract: str
    pdf_url: str | None
    is_preprint: bool
    source: str
    is_classic: bool = False
