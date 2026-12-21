import json

import yaml

from attention import build, notes
from attention.store import write_paper
from tests.test_store import sample


def make_repo(tmp_path):
    write_paper(tmp_path, sample(id="p1", axis="1", concepts=["생성형 AI", "피드백"], read_date="2027-01-02"))
    write_paper(tmp_path, sample(id="p2", axis="4", concepts=["ChatGPT", "LLM 에이전트"], read_date="2027-01-09"))
    write_paper(tmp_path, sample(id="p3", axis="4", concepts=["LLM 에이전트"], read_date="2027-01-09"))
    (tmp_path / "concepts.yml").write_text("생성형 AI:\n  - ChatGPT\n", encoding="utf-8")
    (tmp_path / "week.yml").write_text(yaml.safe_dump({"week": "2027-W02", "lines": ["a", "b", "c"], "paper_ids": ["p2", "p3"]}, allow_unicode=True), encoding="utf-8")


def load(tmp_path, name):
    return json.loads((tmp_path / "docs" / "data" / name).read_text(encoding="utf-8"))


def test_build_graph_concept_threshold(tmp_path):
    make_repo(tmp_path)
    build.build(tmp_path)
    g = load(tmp_path, "graph.json")
    concept_nodes = {n["label"] for n in g["nodes"] if n["type"] == "concept"}
    assert concept_nodes == {"생성형 AI", "LLM 에이전트"}          # ChatGPT → 생성형 AI 로 묶여 2편, 피드백은 1편이라 빠짐
    assert sum(1 for n in g["nodes"] if n["type"] == "axis") == 4
    assert {"source": "p1", "target": "axis-1"} in [{k: l[k] for k in ("source", "target")} for l in g["links"]]


def test_build_papers_sorted_and_week(tmp_path):
    make_repo(tmp_path)
    build.build(tmp_path)
    papers = load(tmp_path, "papers.json")
    assert [p["id"] for p in papers][0] in ("p2", "p3") and papers[-1]["id"] == "p1"
    assert papers[0]["sections"]["연구 목적"]
    assert load(tmp_path, "week.json")["lines"] == ["a", "b", "c"]


def test_build_reads_hand_edits(tmp_path):
    make_repo(tmp_path)
    f = tmp_path / "papers" / "p1.md"
    f.write_text(f.read_text(encoding="utf-8").replace("생각과 행동을 번갈아 하게 해요.", "선생님이 고친 문장"), encoding="utf-8")
    build.build(tmp_path)
    p1 = next(p for p in load(tmp_path, "papers.json") if p["id"] == "p1")
    assert p1["sections"]["연구 목적"] == "선생님이 고친 문장"


def test_build_json_is_valid_utf8_and_notes(tmp_path):
    make_repo(tmp_path)
    notes.write_note(tmp_path, "t-test", "t검정", "두 평균 비교", ["t 검정"], ["p1"],
                     {"쉬운 설명": "a", "교육 연구에서는": "b", "읽을 때 주의할 점": "c"})
    build.build(tmp_path)
    raw = (tmp_path / "docs" / "data" / "notes.json").read_bytes().decode("utf-8")
    assert "t검정" in raw and json.loads(raw)[0]["id"] == "t-test"
