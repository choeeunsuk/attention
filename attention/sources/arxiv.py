"""arXiv API(Atom) 검색."""
from __future__ import annotations

import re
from xml.etree import ElementTree as ET

import requests

from . import UA, Candidate

URL = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom"}


def _t(el) -> str:
    return " ".join((el.text or "").split()) if el is not None else ""


def _parse(payload: bytes) -> list[Candidate]:
    root = ET.fromstring(payload)
    out = []
    for e in root.findall("a:entry", NS):
        aid = re.sub(r"v\d+$", "", _t(e.find("a:id", NS)).rsplit("/abs/", 1)[-1])
        if not aid:
            continue
        pdf = next((l.get("href") for l in e.findall("a:link", NS) if l.get("title") == "pdf"),
                   f"https://arxiv.org/pdf/{aid}")
        out.append(Candidate(
            title=_t(e.find("a:title", NS)),
            authors=", ".join(_t(a.find("a:name", NS)) for a in e.findall("a:author", NS)[:8]),
            venue="arXiv", year=int(_t(e.find("a:published", NS))[:4] or 0), doi=None, arxiv_id=aid,
            url=f"https://arxiv.org/abs/{aid}", abstract=_t(e.find("a:summary", NS)),
            pdf_url=pdf.replace("http://", "https://"), is_preprint=True, source="arxiv"))
    return out


def search(query: str, year_from: int, limit: int = 25) -> list[Candidate]:
    params = {"search_query": f'all:"{query}"', "max_results": limit, "sortBy": "relevance"}
    r = requests.get(URL, params=params, headers=UA, timeout=30)
    r.raise_for_status()
    return [c for c in _parse(r.content) if c.year >= year_from]


def get(arxiv_id: str) -> Candidate | None:
    r = requests.get(URL, params={"id_list": arxiv_id}, headers=UA, timeout=30)
    r.raise_for_status()
    found = _parse(r.content)
    return found[0] if found else None
