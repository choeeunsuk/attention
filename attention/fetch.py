"""원문 받기. 읽은 범위(원문/일부 원문/초록만)는 여기서 스크립트가 정한다."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass

import requests
from pypdf import PdfReader, PdfWriter

from . import config
from .secrets import log
from .sources import UA, Candidate

REF_HEADING = re.compile(r"^\s*(\d+\.?\s*)?(references|bibliography|참고\s*문헌)\s*$", re.I | re.M)
SOURCE_LABEL = {"arxiv": "arXiv", "openalex": "OpenAlex", "kci": "KCI"}
MAX_BYTES = 40 * 1024 * 1024


@dataclass
class FullText:
    pdf: bytes | None
    text: str
    read_scope: str
    checked: str


class NoTextError(Exception):
    """원문도 초록도 없어 읽을 것이 없다."""


MIN_ABSTRACT = 100


def _abstract_only(c: Candidate, today: str, why: str) -> FullText:
    if len((c.abstract or "").strip()) < MIN_ABSTRACT:
        raise NoTextError(f"원문도 초록도 없음: {c.title}")
    label = SOURCE_LABEL.get(c.source, c.source)
    return FullText(None, c.abstract, "초록만", f"{today} {label} 초록만 읽음({why})")


def _download(url: str) -> bytes | None:
    try:
        r = requests.get(url, headers=UA, timeout=60)
        r.raise_for_status()
    except Exception as e:
        log(f"[원문] 내려받기 실패: {type(e).__name__}: {e}")
        return None
    data = r.content
    if not data.startswith(b"%PDF-") or len(data) > MAX_BYTES:
        log(f"[원문] PDF가 아님(Content-Type {r.headers.get('Content-Type')})")
        return None
    return data


def get_fulltext(c: Candidate, today: str) -> FullText:
    if not c.pdf_url:
        return _abstract_only(c, today, "무료 공개 원문을 찾지 못함")
    data = _download(c.pdf_url)
    if data is None:
        return _abstract_only(c, today, "공개 원문을 내려받지 못함")
    try:
        reader = PdfReader(io.BytesIO(data))
        texts = [(p.extract_text() or "") for p in reader.pages]
    except Exception as e:
        log(f"[원문] PDF 읽기 실패: {type(e).__name__}")
        return _abstract_only(c, today, "원문 PDF를 열지 못함")

    total = len(texts)
    ref = next((i for i, t in enumerate(texts) if i > 0 and REF_HEADING.search(t)), None)
    body = ref + 1 if ref is not None else total
    n = min(body, config.MAX_PAGES)
    scope = "원문" if n == body else "일부 원문"

    w = PdfWriter()
    for p in reader.pages[:n]:
        w.add_page(p)
    buf = io.BytesIO()
    w.write(buf)
    text = "\n".join(texts[:n])
    if ref is not None and ref < n:   # 참고문헌 쪽은 참고문헌 제목 앞까지만 대조 글자로
        last = texts[ref]
        m = REF_HEADING.search(last)
        text = "\n".join(texts[:ref] + [last[: m.start()]])

    label = SOURCE_LABEL.get(c.source, c.source)
    checked = f"{today} {label} 공개 PDF 본문 1~{n}쪽을 읽음"
    if scope == "일부 원문":
        checked += f"(본문 {body}쪽 중 앞부분, 나머지는 읽지 않음)"
    return FullText(buf.getvalue(), text, scope, checked)
