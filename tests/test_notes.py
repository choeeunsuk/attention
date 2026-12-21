import yaml

from attention import notes
from attention.summarize import MethodRef


class FakeMessages:
    def __init__(self):
        self.calls = []

    def parse(self, **kw):
        self.calls.append(kw)
        body = notes.NoteBody(easy="쉬운 설명", in_research="교육 연구에서", caution="주의", aliases=["t 검정"])
        return type("R", (), {"stop_reason": "end_turn", "parsed_output": body, "stop_details": None})()


class FakeClient:
    def __init__(self):
        self.beta = type("B", (), {})()
        self.beta.messages = FakeMessages()


def test_ensure_notes_only_new(tmp_path):
    c = FakeClient()
    m1 = MethodRef(id="t-test", name="t검정", one_line="두 평균 비교")
    m2 = MethodRef(id="chain-of-thought", name="생각의 사슬", one_line="단계별 추론")
    assert notes.ensure_notes(tmp_path, [m1], "p1", client=c) == ["t-test"]
    assert notes.ensure_notes(tmp_path, [m1, m2], "p2", client=c) == ["chain-of-thought"]
    assert len(c.beta.messages.calls) == 2
    n = notes.read_note(tmp_path / "notes" / "t-test.md")
    assert n["papers"] == ["p1", "p2"] and n["aliases"] == ["t 검정"] and n["body"]["쉬운 설명"] == "쉬운 설명"


def test_bad_method_id_is_slugged(tmp_path):
    c = FakeClient()
    got = notes.ensure_notes(tmp_path, [MethodRef(id="T Test/../x", name="t", one_line="o")], "p", client=c)
    assert got == ["t-test-x"] and (tmp_path / "notes" / "t-test-x.md").exists()


def test_update_concepts_adds_new_only(tmp_path):
    (tmp_path / "concepts.yml").write_text("생성형 AI:\n  - ChatGPT\n", encoding="utf-8")
    notes.update_concepts(tmp_path, ["생성형 AI", "인지부하"])
    data = yaml.safe_load((tmp_path / "concepts.yml").read_text(encoding="utf-8"))
    assert data == {"생성형 AI": ["ChatGPT"], "인지부하": []}
    assert notes.concept_alias_map(tmp_path)["ChatGPT"] == "생성형 AI"


def test_load_notes_skips_broken_note(tmp_path, capsys):
    from attention.notes import load_notes, write_note
    write_note(tmp_path, "t-test", "t검정", "한 줄", [], ["p1"], {"쉬운 설명": "설명"})
    (tmp_path / "notes" / "bad.md").write_text("머리말 없음", encoding="utf-8")
    notes = load_notes(tmp_path)
    assert [n["id"] for n in notes] == ["t-test"]
    assert "bad.md" in capsys.readouterr().out
