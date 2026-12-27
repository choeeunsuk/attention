"""OpenAlex(https://api.openalex.org) 검색. 열쇠(OPENALEX_API_KEY)가 있으면 붙인다(없어도 됨)."""
from __future__ import annotations

import os
import re

import requests

from . import UA, Candidate

URL = "https://api.openalex.org/works"
OK_TYPES = {"article", "review", "conference-paper", "preprint"}
SELECT = "id,doi,title,publication_year,authorships,primary_location,best_oa_location,abstract_inverted_index,type"


def _abstract(inv: dict | None) -> str:
    if not inv:
        return ""
    pos = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def _params(extra: dict) -> dict:
    p = dict(extra)
    key = os.environ.get("OPENALEX_API_KEY")
    if key:
        p["api_key"] = key
    return p


def _to_candidate(r: dict) -> Candidate | None:
    if r.get("type") not in OK_TYPES or not r.get("title"):
        return None
    src = (r.get("primary_location") or {}).get("source") or {}
    oa = r.get("best_oa_location") or {}
    doi = re.sub(r"^https?://doi\.org/", "", r.get("doi") or "") or None
    preprint = r.get("type") == "preprint" or src.get("type") == "repository"
    venue = src.get("display_name") or ((oa.get("source") or {}).get("display_name")) or ""
    authors = ", ".join(a["author"]["display_name"] for a in r.get("authorships", [])[:8])
    return Candidate(
        title=" ".join(r["title"].split()), authors=authors, venue=venue, year=int(r.get("publication_year") or 0),
        doi=doi, arxiv_id=None, url=(f"https://doi.org/{doi}" if doi else oa.get("landing_page_url") or r["id"]),
        abstract=_abstract(r.get("abstract_inverted_index")), pdf_url=oa.get("pdf_url"),
        is_preprint=preprint, source="openalex")


def search(query: str, year_from: int, limit: int = 25, lang: str | None = None) -> list[Candidate]:
    """lang="ko"면 한국어 논문만 찾는다(국내 학술지 논문이 많이 들어 있다)."""
    flt = f"from_publication_date:{year_from}-01-01,has_abstract:true"
    if lang:
        flt += f",language:{lang}"
    params = _params({"search": query, "per_page": limit, "select": SELECT, "filter": flt})
    r = requests.get(URL, params=params, headers=UA, timeout=30)
    r.raise_for_status()
    out = [_to_candidate(x) for x in r.json().get("results", [])]
    return [c for c in out if c]


def get(doi: str) -> Candidate | None:
    r = requests.get(f"{URL}/doi:{doi}", params=_params({"select": SELECT}), headers=UA, timeout=30)
    r.raise_for_status()
    return _to_candidate(r.json())
