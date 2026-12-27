from pathlib import Path

import pytest

from attention.sources import arxiv, kci, openalex

FX = Path(__file__).parent / "fixtures"


class FakeResp:
    def __init__(self, content: bytes, status=200, ctype="application/json"):
        self.content = content
        self.status_code = status
        self.headers = {"Content-Type": ctype}
        self.text = content.decode("utf-8", "replace")

    def json(self):
        import json
        return json.loads(self.content)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def fake_get(path, calls=None, **kw):
    def get(url, params=None, headers=None, timeout=None):
        if calls is not None:
            calls.append({"url": url, "params": params or {}})
        return FakeResp((FX / path).read_bytes(), **kw)
    return get


def test_openalex_parse_fixture(monkeypatch):
    monkeypatch.setattr(openalex.requests, "get", fake_get("openalex.json"))
    out = openalex.search("ChatGPT students", 2023)
    titles = [c.title for c in out]
    assert any(t.startswith("Does ChatGPT Help With Introductory Programming") for t in titles)
    c = next(c for c in out if c.doi == "10.1145/3639474.3640076")
    assert c.year == 2024 and c.pdf_url.startswith("https://dl.acm.org/")
    assert len(c.abstract.split()) > 20          # inverted index 복원
    assert c.authors.startswith("Yuankai Xue")
    assert not any(c.title.startswith("Hypothetical Learning Trajectory") for c in out)  # book-chapter 제외


def test_openalex_key_goes_in_params_not_logged(monkeypatch):
    calls = []
    monkeypatch.setenv("OPENALEX_API_KEY", "oa-secret")
    monkeypatch.setattr(openalex.requests, "get", fake_get("openalex.json", calls))
    openalex.search("x", 2023)
    assert calls[0]["params"]["api_key"] == "oa-secret"


def test_arxiv_parse_fixture(monkeypatch):
    monkeypatch.setattr(arxiv.requests, "get", fake_get("arxiv.xml", ctype="application/atom+xml"))
    out = arxiv.search("LLM agents", 2023)
    assert out and out[0].arxiv_id and out[0].is_preprint
    assert out[0].pdf_url.startswith("https://arxiv.org/pdf/")
    assert out[0].abstract and out[0].year >= 2023


def test_kci_parse_fixture(monkeypatch):
    monkeypatch.setattr(kci.requests, "get", fake_get("kci.xml", ctype="text/xml"))
    out = kci.search("k", "생성형 AI", 2020)
    first = out[0]
    assert first.title == "생성형 AI를 활용한 중학교 정보 수업의 효과"
    assert first.abstract.startswith("이 연구는 중학생 60명")       # 한국어 초록 우선
    assert first.authors == "김가람; 이나래"
    assert first.venue == "정보교육학회논문지" and first.year == 2025
    assert first.pdf_url is None and first.source == "kci"


def test_kci_bad_key_message_hides_key(monkeypatch):
    monkeypatch.setattr(kci.requests, "get",
                        lambda *a, **k: FakeResp("등록되지 않은 key 입니다".encode(), ctype="text/xml"))
    with pytest.raises(kci.KciError) as e:
        kci.search("secret-key-123", "x", 2020)
    assert "secret-key-123" not in str(e.value)


def test_openalex_korean_search_adds_language_filter(monkeypatch):
    calls = []
    monkeypatch.setattr(openalex.requests, "get", fake_get("openalex.json", calls))
    openalex.search("컴퓨팅 사고력", 2020, lang="ko")
    assert "language:ko" in calls[0]["params"]["filter"]
    openalex.search("ChatGPT", 2023)
    assert "language" not in calls[1]["params"]["filter"]
