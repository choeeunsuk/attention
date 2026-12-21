"""요약 속 숫자가 원문 글자에 실제로 있는지 코드로 대조한다."""
from __future__ import annotations

import re

from .summarize import Summary

NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*%?")
YEAR = re.compile(r"^(19|20)\d\d$")


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).replace(",", "")


def _numbers(text: str) -> list[str]:
    out = []
    for n in NUM.findall(text):
        bare = n.rstrip("%").replace(",", "")
        if len(bare.replace(".", "")) < 2 or YEAR.match(bare):
            continue
        out.append(n)
    return out


def _texts(s: Summary) -> list[tuple[str, str]]:
    return list(s.sections.items()) + [(row, row) for row in s.result_table]


def check_numbers(s: Summary, source: str) -> tuple[list[str], list[str]]:
    src = _norm(source)
    found, missing = [], []
    for _, text in _texts(s):
        for n in _numbers(text):
            bare = n.rstrip("%").replace(",", "")
            target = found if bare in src else missing
            if n not in target:
                target.append(n)
    return found, missing


def mark_unverified(s: Summary, missing: list[str]) -> list[str]:
    if not missing:
        return []
    return [label for label, text in _texts(s) if any(m in _numbers(text) for m in missing)]
