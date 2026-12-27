"""후보 논문을 선생님 관심과 가까운 순으로 고른다(Claude가 초록을 보고 1~5점)."""
from __future__ import annotations

from pydantic import BaseModel, Field

from . import config
from .secrets import log
from .sources import Candidate
from .summarize import BETAS

SYSTEM = (
    "당신은 논문 고르기를 돕는 연구 조교예요. 독자는 중학교 정보 교사이고, 인공지능빅데이터 융합교육 "
    "대학원에 다니며 생성형 AI 교육·바이브코딩·정보교육·AI 에이전트와 LLM 작동 원리를 공부해요. "
    "중학교 정보 수업과 자기 연구에 바로 쓸 수 있는 논문을 가장 높게 쳐요.\n"
    "점수: 5 = 바로 수업·연구에 쓸 만큼 딱 맞음, 4 = 꽤 가까움, 3 = 주제는 맞지만 대상·맥락이 멂"
    "(예: 대학·기업), 2 = 걸치기만 함, 1 = 이 축과 무관함.\n"
    "초록에 쓰인 내용만 보고 판단해요. 인용 수나 학술지 이름으로 점수를 올리지 않아요."
)
ABSTRACT_CHARS = 1200


class Score(BaseModel):
    index: int
    score: int = Field(ge=1, le=5)
    reason: str


class Ranking(BaseModel):
    scores: list[Score]


def _prompt(cands: list[Candidate], axis: config.Axis) -> str:
    lines = [f"축: «{axis.name}». 이 축에서 일주일에 한 편 읽을 논문을 고르려 해요.",
             "아래 후보마다 점수(1~5)와 이유 한 줄을 주세요.", ""]
    for i, c in enumerate(cands):
        lines += [f"[{i}] {c.title} ({c.year}, {c.venue})", (c.abstract or "")[:ABSTRACT_CHARS], ""]
    return "\n".join(lines)


def rank(cands: list[Candidate], axis_key: str, *, client) -> list[Candidate]:
    """점수 높은 순(같으면 원문 PDF 있는 것 먼저), 1점은 뺀다. 고전은 두 번째 자리를 지킨다.
    실패하면 받은 순서를 그대로 돌려준다."""
    classics = [c for c in cands if c.is_classic]
    fresh = [c for c in cands if not c.is_classic]
    if not fresh:
        return cands
    try:
        resp = client.beta.messages.parse(
            model=config.MODEL, max_tokens=4000, betas=BETAS, fallbacks="default",
            output_config={"effort": "low"}, system=SYSTEM,
            messages=[{"role": "user", "content": _prompt(fresh, config.AXES[axis_key])}],
            output_format=Ranking)
        if resp.stop_reason in ("refusal", "max_tokens") or resp.parsed_output is None:
            raise RuntimeError(f"stop_reason={resp.stop_reason}")
        score = {s.index: s.score for s in resp.parsed_output.scores if 0 <= s.index < len(fresh)}
    except Exception as e:
        log(f"[{axis_key}] 관심 순 정렬 실패(받은 순서로 계속): {type(e).__name__}: {e}")
        return cands
    order = sorted(range(len(fresh)), key=lambda i: (-score.get(i, 2), fresh[i].pdf_url is None, i))
    kept = [fresh[i] for i in order if score.get(i, 2) > 1] or [fresh[i] for i in order]
    for i in order:
        log(f"[{axis_key}] 관심 {score.get(i, '?')}점: {fresh[i].title}")
    if classics:
        kept.insert(1, classics[0])
    return kept
