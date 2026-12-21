"""열쇠 다루기: 로그·예외 글에서 열쇠 값을 지우고, 로컬 .env를 읽는다(값은 찍지 않음)."""
from __future__ import annotations

import os
import re
from pathlib import Path

KEY_NAMES = ("ANTHROPIC_API_KEY", "KCI_API_KEY", "OPENALEX_API_KEY")


def scrub(msg: object) -> str:
    s = str(msg)
    for name in KEY_NAMES:
        v = os.environ.get(name)
        if v and len(v) >= 4:
            s = s.replace(v, "***")
    s = re.sub(r"(key|api_key|apikey)=[^&\s'\"]+", r"\1=***", s, flags=re.I)
    return re.sub(r"sk-ant-[A-Za-z0-9_\-]+", "***", s)


def log(*parts: object) -> None:
    print(scrub(" ".join(str(p) for p in parts)), flush=True)


def load_env(path: Path) -> None:
    """로컬 실행용: KEY=VALUE 줄을 환경 변수로(이미 있으면 그대로)."""
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
