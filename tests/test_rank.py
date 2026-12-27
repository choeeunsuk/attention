from attention import rank as rk
from tests.test_select import cand


class FakeMessages:
    def __init__(self, scores=None, error=None, stop="end_turn"):
        self.calls, self.scores, self.error, self.stop = [], scores, error, stop

    def parse(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        out = rk.Ranking(scores=[rk.Score(index=i, score=s, reason="r") for i, s in self.scores])
        return type("R", (), {"stop_reason": self.stop, "parsed_output": out, "stop_details": None})()


def client(**kw):
    c = type("C", (), {})()
    c.beta = type("B", (), {})()
    c.beta.messages = FakeMessages(**kw)
    return c


def test_rank_orders_by_score_then_pdf_and_drops_unrelated():
    cs = [cand("Low"), cand("High no pdf"), cand("High pdf", pdf="p.pdf"), cand("Unrelated", pdf="x.pdf")]
    cl = client(scores=[(0, 2), (1, 5), (2, 5), (3, 1)])
    out = rk.rank(cs, "1", client=cl)
    assert [c.title for c in out] == ["High pdf", "High no pdf", "Low"]


def test_rank_keeps_classic_second():
    cs = [cand("A"), cand("Classic", classic=True), cand("B")]
    out = rk.rank(cs, "4", client=client(scores=[(0, 3), (1, 4)]))
    assert [c.title for c in out] == ["B", "Classic", "A"]


def test_rank_falls_back_to_given_order_on_error(capsys):
    cs = [cand("A"), cand("B")]
    assert rk.rank(cs, "2", client=client(error=RuntimeError("529"))) == cs
    cs2 = [cand("A"), cand("B")]
    assert rk.rank(cs2, "2", client=client(scores=[], stop="refusal")) == cs2
    assert "관심 순 정렬 실패" in capsys.readouterr().out


def test_rank_keeps_all_if_everything_unrelated():
    cs = [cand("A"), cand("B")]
    assert [c.title for c in rk.rank(cs, "3", client=client(scores=[(0, 1), (1, 1)]))] == ["A", "B"]


def test_rank_request_shape():
    cs = [cand("Middle school CT study")]
    cl = client(scores=[(0, 4)])
    rk.rank(cs, "3", client=cl)
    kw = cl.beta.messages.calls[0]
    text = kw["messages"][0]["content"]
    assert kw["model"] == "claude-opus-5-5" and kw["output_format"] is rk.Ranking
    assert kw["fallbacks"] == "default" and "temperature" not in kw
    assert "[0] Middle school CT study" in text and "중학교 정보" in kw["system"]
