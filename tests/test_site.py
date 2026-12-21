import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
HTML = (DOCS / "index.html").read_text(encoding="utf-8") if (DOCS / "index.html").exists() else ""


def test_site_references_exist():
    refs = re.findall(r'(?:src|href)="([^"#:]+)"', HTML)
    local = [r for r in refs if not r.startswith("//")]
    assert local, "index.html이 부르는 파일이 없음"
    for r in local:
        assert (DOCS / r.split("?")[0]).exists(), r


def test_site_has_three_tabs():
    for name in ("읽은 논문", "연결망", "방법 노트"):
        assert name in HTML


def test_no_external_cdn_except_font():
    for src in re.findall(r'<script[^>]+src="([^"]+)"', HTML):
        assert not src.startswith("http"), src
    for href in re.findall(r'<link[^>]+href="(https?://[^"]+)"', HTML):
        assert "pretendard" in href.lower() or "jsdelivr.net" in href, href


def test_css_keeps_korean_words():
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    assert "word-break: keep-all" in css and "overflow-wrap: break-word" in css


def test_outside_links_allow_only_http():
    js = (DOCS / "js" / "list.js").read_text(encoding="utf-8")
    assert "safeUrl(" in js and "https?:" in js
