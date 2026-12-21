import pytest

from attention import summarize as sm
from attention.fetch import FullText
from tests.test_select import cand


def fake_summary():
    return sm.Summary(purpose="목적", background="배경", method="방법", results="결과 42.7", implications="시사점",
                      extension="확장", keywords=["a", "b", "c", "d"], concepts=["생성형 AI"],
                      methods=[sm.MethodRef(id="t-test", name="t검정", one_line="두 평균 비교")],
                      result_table=["| a | b |"], kind="최신")


class FakeMessages:
    def __init__(self, stop="end_turn"):
        self.calls, self.stop = [], stop

    def parse(self, **kw):
        self.calls.append(kw)
        return type("R", (), {"stop_reason": self.stop, "parsed_output": fake_summary(), "stop_details": None})()


class FakeClient:
    def __init__(self, stop="end_turn"):
        self.beta = type("B", (), {})()
        self.beta.messages = FakeMessages(stop)


def test_summarize_sends_pdf_document_block():
    client = FakeClient()
    ft = FullText(b"%PDF-1.4 x", "text", "원문", "c")
    s = sm.summarize(cand("T"), ft, "4", client=client)
    kw = client.beta.messages.calls[0]
    block = kw["messages"][0]["content"][0]
    assert block["type"] == "document" and block["source"]["media_type"] == "application/pdf"
    assert kw["model"] == "claude-opus-5-5" and kw["output_format"] is sm.Summary
    assert kw["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in kw["betas"]
    assert "temperature" not in kw
    assert "중학교 3학년" in kw["messages"][0]["content"][-1]["text"]
    assert s.sections["결과"] == "결과 42.7" and list(s.sections) == ["연구 목적", "이론적 배경", "방법", "결과", "시사점", "확장"]


def test_summarize_abstract_only_sends_text():
    client = FakeClient()
    sm.summarize(cand("T"), FullText(None, "abstract text", "초록만", "c"), "1", client=client)
    content = client.beta.messages.calls[0]["messages"][0]["content"]
    assert content[0]["type"] == "text" and "abstract text" in content[0]["text"]
    assert "초록만" in content[-1]["text"]


def test_summarize_refusal_raises():
    with pytest.raises(sm.SummaryError):
        sm.summarize(cand("T"), FullText(None, "a", "초록만", "c"), "1", client=FakeClient(stop="refusal"))


def test_summarize_passes_known_concepts():
    client = FakeClient()
    sm.summarize(cand("T"), FullText(None, "a", "초록만", "c"), "1", client=client, known_concepts=["생성형 AI", "인지부하"])
    assert "생성형 AI, 인지부하" in client.beta.messages.calls[0]["messages"][0]["content"][-1]["text"]
