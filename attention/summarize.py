"""Claude API로 논문 한 편을 요약한다(공식 SDK, 구조화 출력)."""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from . import config
from .fetch import FullText
from .sources import Candidate
from .store import SECTION_KEYS

SYSTEM = (Path(__file__).parent / "prompts" / "attn_system.md").read_text(encoding="utf-8")
BETAS = ["server-side-fallback-2026-07-01"]


class SummaryError(Exception):
    pass


class MethodRef(BaseModel):
    id: str
    name: str
    one_line: str


class Summary(BaseModel):
    purpose: str
    background: str
    method: str
    results: str
    implications: str
    extension: str
    keywords: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)
    methods: list[MethodRef] = Field(default_factory=list)
    result_table: list[str] = Field(default_factory=list)
    kind: Literal["최신", "본류"] = "최신"

    @property
    def sections(self) -> dict[str, str]:
        vals = [self.purpose, self.background, self.method, self.results, self.implications, self.extension]
        return dict(zip(SECTION_KEYS, vals))


def _client():
    import anthropic
    return anthropic.Anthropic()


def _instruction(c: Candidate, ft: FullText, axis_key: str, known_concepts=()) -> str:
    axis = config.AXES[axis_key]
    lines = [
        f"이 논문은 «{axis.name}» 축으로 읽어요.",
        f"논문 정보: {c.title} / {c.authors} / {c.venue} / {c.year}",
        f"«확장»(extension) 칸 제목은 «{axis.ext_label}»이고, 내용은 {axis.ext_hint}를 써요.",
    ]
    if ft.read_scope == "초록만":
        lines.append("이번에는 원문을 구하지 못해 초록만 받았어요(읽은 범위: 초록만).")
    elif ft.read_scope == "일부 원문":
        lines.append("원문 앞부분만 받았어요(읽은 범위: 일부 원문). 받지 못한 부분은 추측하지 말아요.")
    if known_concepts:
        lines.append("이미 쓰고 있는 개념 이름(같은 뜻이면 이 이름을 그대로 써요): " + ", ".join(known_concepts))
    if c.is_classic:
        lines.append("이 논문은 이 분야의 고전이에요. kind는 «본류»로 해요.")
    return "\n".join(lines)


def summarize(c: Candidate, ft: FullText, axis_key: str, *, client=None, known_concepts=()) -> Summary:
    client = client or _client()
    if ft.pdf is not None:
        first = {"type": "document",
                 "source": {"type": "base64", "media_type": "application/pdf",
                            "data": base64.standard_b64encode(ft.pdf).decode("ascii")}}
    else:
        first = {"type": "text", "text": f"초록:\n{ft.text}"}
    resp = client.beta.messages.parse(
        model=config.MODEL, max_tokens=16000, betas=BETAS, fallbacks="default",
        output_config={"effort": "high"}, system=SYSTEM,
        messages=[{"role": "user", "content": [first, {"type": "text", "text": _instruction(c, ft, axis_key, known_concepts)}]}],
        output_format=Summary,
    )
    if resp.stop_reason == "refusal":
        raise SummaryError(f"요약 거절: {getattr(resp.stop_details, 'category', None)}")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise SummaryError(f"요약이 끝나지 않음: {resp.stop_reason}")
    return resp.parsed_output
