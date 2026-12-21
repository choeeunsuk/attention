import pytest

from attention.store import Paper, load_all, norm_title, paper_id, read_paper, write_paper


def sample(**kw):
    base = dict(
        id="arxiv-2210-03629", title="ReAct: Synergizing Reasoning and Acting", authors="Yao, S., & Zhao, J.",
        venue="ICLR", year=2023, doi=None, url="https://arxiv.org/abs/2210.03629", axis="4", kind="본류",
        read_scope="원문", checked="2027-01-09 arXiv 공개 PDF 본문 1~9쪽을 읽음", read_date="2027-01-09",
        keywords=["ReAct", "LLM agent"], concepts=["LLM 에이전트"], methods=["chain-of-thought"],
        sections={"연구 목적": "생각과 행동을 번갈아 하게 해요.", "이론적 배경": "배경", "방법": "방법",
                  "결과": "결과 | 줄", "시사점": "시사점", "확장": "확장"},
        result_table=["| 방법 | HotpotQA |", "| ReAct | 27.4 |"], unverified=[],
    )
    base.update(kw)
    return Paper(**base)


def test_roundtrip(tmp_path):
    p = sample()
    path = write_paper(tmp_path, p)
    assert path == tmp_path / "papers" / "arxiv-2210-03629.md"
    assert read_paper(path) == p


def test_write_paper_refuses_overwrite(tmp_path):
    write_paper(tmp_path, sample())
    with pytest.raises(FileExistsError):
        write_paper(tmp_path, sample(title="다른 제목"))


def test_load_all(tmp_path):
    write_paper(tmp_path, sample())
    write_paper(tmp_path, sample(id="doi-10-1-2", doi="10.1/2"))
    assert sorted(p.id for p in load_all(tmp_path)) == ["arxiv-2210-03629", "doi-10-1-2"]


def test_paper_id_forms():
    assert paper_id("10.1145/3544548.3580919", None, "x") == "doi-10-1145-3544548-3580919"
    assert paper_id(None, "2210.03629", "x") == "arxiv-2210-03629"
    assert paper_id("https://doi.org/10.1/AB", None, "x") == "doi-10-1-ab"
    assert paper_id(None, None, "생성형 AI 수업!") == "title-생성형-ai-수업"


def test_norm_title():
    assert norm_title("ReAct: Synergizing Reasoning and Acting in LMs") == norm_title("react  synergizing reasoning and acting in LMs!")
    assert norm_title("생성형 AI, 교육") == "생성형ai교육"


def test_hand_edited_file_with_crlf_bom_and_extra_field(tmp_path):
    from attention.store import load_all
    write_paper(tmp_path, sample())
    f = next((tmp_path / "papers").glob("*.md"))
    text = f.read_text(encoding="utf-8").replace("---\n", "---\nmemo: 좋음\n", 1)
    f.write_bytes(b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8"))
    papers = load_all(tmp_path)
    assert len(papers) == 1 and papers[0].title == sample().title
    assert papers[0].sections["결과"] == sample().sections["결과"]


def test_load_all_skips_broken_file(tmp_path, capsys):
    from attention.store import load_all
    write_paper(tmp_path, sample())
    (tmp_path / "papers" / "broken.md").write_text("---\ntitle: [깨진\n---\n", encoding="utf-8")
    (tmp_path / "papers" / "nohead.md").write_text("머리말 없음", encoding="utf-8")
    assert len(load_all(tmp_path)) == 1
    assert "broken.md" in capsys.readouterr().out
