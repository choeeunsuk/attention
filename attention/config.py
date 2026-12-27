"""어텐션 설정: 모델, 분량, 연구 축과 축 돌리기."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

MODEL = "claude-opus-5-5"   # 비용을 줄이려면 "claude-sonnet-5-5"
MAX_PAGES = 12              # 원문은 앞 본문 12쪽까지만 넘긴다
PER_WEEK = 2                # 주마다 읽는 편수
CANDIDATES_PER_AXIS = 5     # 축마다 시도해 볼 후보 수(관심 순 앞에서부터)
RANK_POOL = 12              # Claude가 관심 순으로 점수를 매길 후보 수

RESEARCH_HINT = ("정보 교사이자 인공지능빅데이터 융합교육 대학원생인 선생님의 연구와 "
                 "중학교 정보 수업으로 어떻게 넓힐지")


@dataclass(frozen=True)
class Axis:
    key: str
    name: str
    ext_label: str
    ext_hint: str
    year_from: int
    allow_preprint: bool
    queries_en: tuple[str, ...]
    queries_ko: tuple[str, ...]
    classics: tuple[str, ...]   # "doi:..." 또는 "arxiv:..."


AXES: dict[str, Axis] = {
    "1": Axis(
        "1", "생성형 AI 교육", "내 연구·수업으로 넓히기", RESEARCH_HINT, 2023, False,
        ("generative AI secondary school students learning", "ChatGPT middle school classroom",
         "large language model tutoring K-12", "generative AI teacher instructional design"),
        ("생성형 AI 교육", "챗GPT 수업", "중학교 생성형 AI"),
        ("doi:10.3102/003465430298487", "doi:10.1080/00461520.2011.611369", "doi:10.3102/0013189X013006004"),
    ),
    "2": Axis(
        "2", "바이브코딩", "내 연구·수업으로 넓히기", RESEARCH_HINT, 2023, False,
        ("AI code generation novice programmers", "large language models programming education K-12",
         "GitHub Copilot students introductory programming", "vibe coding natural language programming learners"),
        ("생성형 AI 프로그래밍 교육", "AI 코딩 도구 학습", "바이브 코딩"),
        ("doi:10.1076/csed.13.2.137.14200", "doi:10.1207/s1532690xci0201_3", "arxiv:2107.03374"),
    ),
    "3": Axis(
        "3", "정보교육", "내 연구·수업으로 넓히기", RESEARCH_HINT, 2020, False,
        ("computational thinking middle school", "computer science curriculum secondary school",
         "programming instruction middle school students", "informatics teacher professional development"),
        ("컴퓨팅 사고력", "정보 교육과정", "정보 수업 설계", "중학교 정보"),
        ("doi:10.1145/1118178.1118215", "doi:10.3102/0013189X12463051", "doi:10.1016/j.edurev.2017.09.003"),
    ),
    "4": Axis(
        "4", "AI 에이전트·LLM 작동 원리", "중3 정보 수업에서 가르치는 법",
        "이 기술을 중학교 3학년 정보 수업에서 어떤 활동으로 가르칠 수 있을지(구체적인 활동 하나)",
        2023, True,
        ("LLM agents tool use", "large language model agent planning reasoning",
         "mechanistic interpretability transformer language model", "retrieval augmented generation language model"),
        (),
        ("arxiv:1706.03762", "arxiv:2201.11903", "arxiv:2210.03629", "arxiv:2005.14165"),
    ),
}


def axes_for_week(d: date) -> tuple[str, str]:
    """ISO 주 번호가 홀수면 ①+④, 짝수면 ②+③."""
    return ("1", "4") if d.isocalendar().week % 2 == 1 else ("2", "3")
