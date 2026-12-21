"""KCI 오픈 API 논문 검색(articleSearch).

논문키워드분석기(pkl/kci.py, 같은 사용자의 코드)의 확인 내용을 옮김:
- GET https://open.kci.go.kr/po/openapi/openApiSearch.kci
- apiCode=articleSearch, key, title(필수), dateFrom(YYYYMM), displayCount(최대 100)
- 응답 XML: outputData/record/{journalInfo, articleInfo}
- 기본 curl User-Agent를 막으므로 User-Agent를 따로 보낸다. KCI에는 원문 PDF 주소가 없다.
열쇠는 예외 글에 넣지 않는다.
"""
from __future__ import annotations

import re
from xml.etree import ElementTree as ET

import requests

from . import UA, Candidate

URL = "https://open.kci.go.kr/po/openapi/openApiSearch.kci"
_HANGUL = re.compile("[가-힣]")
KEY_ERRORS = ("등록되지 않은 key", "사용기간이 종료")


class KciError(Exception):
    pass


def _t(el) -> str:
    return " ".join((el.text or "").split()) if el is not None else ""


def _pick_lang(els) -> str:
    els = [e for e in els if _t(e)]
    for e in els:
        if e.get("lang") == "original":
            return _t(e)
    return _t(els[0]) if els else ""


def _pick_abstract(els) -> str:
    els = [e for e in els if len(_t(e)) >= 5]
    ordered = sorted(els, key=lambda e: e.get("lang") != "original")
    for e in ordered:
        if _HANGUL.search(_t(e)):
            return _t(e)
    return _t(ordered[0]) if ordered else ""


def parse(payload: bytes) -> list[Candidate]:
    body = payload.decode("utf-8", errors="replace")
    if any(m in body for m in KEY_ERRORS):
        raise KciError("KCI API 키가 올바르지 않거나 기간이 끝났습니다.")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as e:
        raise KciError("KCI 응답이 XML이 아닙니다.") from e
    out = []
    for rec in root.findall("./outputData/record"):
        art, jour = rec.find("articleInfo"), rec.find("journalInfo")
        if art is None:
            continue
        authors = [re.sub(r"\s*\(.*\)\s*$", "", _t(a)) for a in art.findall("./author-group/author")]
        aid = art.get("article-id", "")
        out.append(Candidate(
            title=_pick_lang(art.findall("./title-group/article-title")),
            authors="; ".join(a for a in authors if a),
            venue=_t(jour.find("journal-name")) if jour is not None else "",
            year=int(_t(jour.find("pub-year")) or 0) if jour is not None else 0,
            doi=None, arxiv_id=None,
            url=f"https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId={aid}",
            abstract=_pick_abstract(art.findall("./abstract-group/abstract")),
            pdf_url=None, is_preprint=False, source="kci"))
    return out


def search(key: str, query: str, year_from: int, limit: int = 25) -> list[Candidate]:
    params = {"apiCode": "articleSearch", "key": key.strip(), "title": query.strip(),
              "displayCount": max(1, min(100, limit)), "dateFrom": f"{year_from}01"}
    try:
        r = requests.get(URL, params=params, headers=UA, timeout=30)
    except Exception as e:
        raise KciError(f"KCI에 연결하지 못했습니다({type(e).__name__}).") from None
    if r.status_code != 200:
        raise KciError(f"KCI 응답 HTTP {r.status_code}")
    return [c for c in parse(r.content) if c.year >= year_from]
