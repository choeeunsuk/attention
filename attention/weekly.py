"""매주 실행기: python -m attention.weekly [--axes 1,4] [--count 2] [--force] [--dry-run] [--root .]"""
from __future__ import annotations

import argparse
import math
import os
import random
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from pydantic import BaseModel

from . import config
from .build import build
from .rank import rank
from .fetch import get_fulltext
from .notes import ensure_notes, load_concepts, slug, update_concepts
from .secrets import log
from .select import cand_id, pick
from .store import Paper, load_all, write_paper
from .summarize import BETAS, SYSTEM, summarize
from .verify import check_numbers, mark_unverified

KST = ZoneInfo("Asia/Seoul")


def today_kst():
    return datetime.now(KST).date()


def this_week() -> str:
    iso = today_kst().isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _client():
    import anthropic
    return anthropic.Anthropic()


class WeekLines(BaseModel):
    lines: list[str]


def week_lines(papers: list[Paper], client=None) -> list[str]:
    """이번 주에 읽은 논문을 세 줄로. 실패하면 제목과 시사점 첫 문장으로 대신한다."""
    try:
        client = client or _client()
        ask = "이번 주에 어텐이 읽은 논문이에요. 바쁜 선생님이 이것만 읽어도 되게 세 줄(각 한 문장)로 정리해 주세요.\n\n"
        ask += "\n\n".join(f"- {p.title}\n  결과: {p.sections.get('결과','')}\n  시사점: {p.sections.get('시사점','')}" for p in papers)
        r = client.beta.messages.parse(model=config.MODEL, max_tokens=4000, betas=BETAS, fallbacks="default",
                                       output_config={"effort": "low"}, system=SYSTEM,
                                       messages=[{"role": "user", "content": ask}], output_format=WeekLines)
        if r.parsed_output and r.parsed_output.lines:
            return r.parsed_output.lines[:3]
    except Exception as e:
        log(f"[주간 요약] 실패, 제목으로 대신함: {type(e).__name__}: {e}")
    return [f"{p.title}: {p.sections.get('시사점', '').split('. ')[0]}" for p in papers][:3]


def _paper(c, ft, s, axis_key: str, today: str, missing: list[str]) -> Paper:
    axis = config.AXES[axis_key]
    kind = "본류" if (c.is_classic or c.year < axis.year_from) else "최신"
    checked = ft.checked + (f" / 숫자 대조: 원문에서 못 찾은 숫자 {', '.join(missing)}" if missing else " / 숫자 대조: 모두 원문에 있음")
    return Paper(id=cand_id(c), title=c.title, authors=c.authors, venue=c.venue, year=c.year, doi=c.doi,
                 url=c.url, axis=axis_key, kind=kind, read_scope=ft.read_scope, checked=checked, read_date=today,
                 keywords=list(s.keywords), concepts=list(s.concepts), methods=[slug(m.id) for m in s.methods],
                 sections=s.sections, result_table=list(s.result_table), unverified=mark_unverified(s, missing))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--axes", default="")
    ap.add_argument("--count", type=int, default=config.PER_WEEK)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    root = Path(a.root)
    week = this_week()
    today = today_kst().isoformat()

    wf = root / "week.yml"
    if wf.exists() and not a.force:
        if (yaml.safe_load(wf.read_text(encoding="utf-8")) or {}).get("week") == week:
            log(f"{week}은 이미 읽었어요. 건너뜀.")
            return 0
    if not os.environ.get("ANTHROPIC_API_KEY") and not a.dry_run:
        log("ANTHROPIC_API_KEY가 없어요.")
        return 2

    axes = [x.strip() for x in a.axes.split(",") if x.strip()] or list(config.axes_for_week(today_kst()))
    per_axis = math.ceil(a.count / len(axes))
    existing = load_all(root)
    rng = random.Random(week)
    kci_key = os.environ.get("KCI_API_KEY") or None
    client = None if a.dry_run else _client()

    done: list[Paper] = []
    new_notes: list[str] = []
    for axis_key in axes:
        want = min(per_axis, a.count - len(done))
        got = 0
        cands = pick(axis_key, existing, kci_key=kci_key, rng=rng)
        if client is not None:
            cands = rank(cands, axis_key, client=client)
        for c in cands[: config.CANDIDATES_PER_AXIS]:
            if got >= want:
                break
            log(f"[{axis_key}] 시도: {c.title} ({c.year}, {c.source})")
            if a.dry_run:
                got += 1
                continue
            try:
                ft = get_fulltext(c, today)
                s = summarize(c, ft, axis_key, client=client, known_concepts=list(load_concepts(root)))
                _, missing = check_numbers(s, ft.text)
                p = _paper(c, ft, s, axis_key, today, missing)
                write_paper(root, p)
            except Exception as e:
                log(f"[{axis_key}] 건너뜀: {type(e).__name__}: {e}")
                continue
            try:   # 논문은 이미 썼으므로 노트·개념이 실패해도 그 논문은 이번 주 몫으로 센다
                new_notes += ensure_notes(root, s.methods, p.id, client=client)
                update_concepts(root, list(s.concepts))
            except Exception as e:
                log(f"[{axis_key}] 노트·개념 갱신 실패(논문은 남김): {type(e).__name__}: {e}")
            existing.append(p)
            done.append(p)
            got += 1
            log(f"[{axis_key}] 완료: {p.id} ({p.read_scope}, 확인 필요 {len(p.unverified)}곳)")

    if a.dry_run:
        return 0
    if not done:
        log("이번 주에는 한 편도 만들지 못했어요.")
        return 1
    lines = week_lines(done, client=client)
    wf.write_text(yaml.safe_dump({"week": week, "lines": lines, "paper_ids": [p.id for p in done]},
                                 allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n")
    build(root)
    scopes = {s: sum(p.read_scope == s for p in done) for s in ("원문", "일부 원문", "초록만")}
    detail = ", ".join(f"{k} {v}" for k, v in scopes.items() if v)
    log(f"요약: {len(done)}편 ({detail}), 확인 필요 {sum(len(p.unverified) for p in done)}곳, 새 노트 {len(new_notes)}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
