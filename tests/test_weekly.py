import yaml

from attention import weekly
from attention.fetch import FullText
from attention.store import load_all
from tests.test_select import cand
from tests.test_summarize import fake_summary


def setup(monkeypatch, tmp_path, cands, fail_titles=(), err_msg="boom"):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-xyz")
    monkeypatch.setattr(weekly, "_client", lambda: object())
    monkeypatch.setattr(weekly, "pick", lambda axis, existing, kci_key, rng: [c for c in cands if c.venue == axis])
    monkeypatch.setattr(weekly, "get_fulltext", lambda c, today: FullText(None, "abstract 42.7 " + c.title, "초록만", f"{today} 초록만"))

    def summ(c, ft, axis, client=None, known_concepts=()):
        if c.title in fail_titles:
            raise RuntimeError(err_msg)
        return fake_summary()
    monkeypatch.setattr(weekly, "summarize", summ)
    monkeypatch.setattr(weekly, "ensure_notes", lambda root, methods, pid, client=None: [m.id for m in methods])
    monkeypatch.setattr(weekly, "rank", lambda cands, axis, client=None: cands)
    monkeypatch.setattr(weekly, "week_lines", lambda papers, client=None: ["한 줄", "두 줄", "세 줄"])


def c(title, axis):
    x = cand(title, doi=f"10.1/{abs(hash(title)) % 10000}")
    x.venue = axis
    return x


def test_weekly_writes_two_papers(monkeypatch, tmp_path, capsys):
    setup(monkeypatch, tmp_path, [c("A1", "1"), c("A4", "4")])
    assert weekly.main(["--axes", "1,4", "--force"]) == 0
    papers = load_all(tmp_path)
    assert sorted(p.axis for p in papers) == ["1", "4"]
    assert all(p.read_scope == "초록만" for p in papers)
    assert (tmp_path / "docs" / "data" / "papers.json").exists()
    week = yaml.safe_load((tmp_path / "week.yml").read_text(encoding="utf-8"))
    assert week["lines"] == ["한 줄", "두 줄", "세 줄"] and len(week["paper_ids"]) == 2
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith("요약: 2편")


def test_weekly_skips_failed_candidate(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, [c("Bad", "2"), c("Good", "2"), c("G3", "3")], fail_titles=("Bad",))
    assert weekly.main(["--axes", "2,3", "--force"]) == 0
    assert sorted(p.title for p in load_all(tmp_path)) == ["G3", "Good"]


def test_weekly_zero_papers_exits_nonzero(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, [c("Bad", "1")], fail_titles=("Bad",))
    assert weekly.main(["--axes", "1", "--force"]) == 1
    assert not (tmp_path / "week.yml").exists()


def test_weekly_already_done_this_week_exits_zero(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, [c("A1", "1")])
    (tmp_path / "week.yml").write_text(yaml.safe_dump({"week": weekly.this_week(), "lines": [], "paper_ids": []}), encoding="utf-8")
    assert weekly.main([]) == 0
    assert load_all(tmp_path) == []


def test_weekly_log_has_no_key(monkeypatch, tmp_path, capsys):
    setup(monkeypatch, tmp_path, [c("Bad", "1"), c("Ok", "1")], fail_titles=("Bad",), err_msg="401 key sk-ant-secret-xyz invalid")
    weekly.main(["--axes", "1", "--count", "1", "--force"])
    assert "sk-ant-secret-xyz" not in capsys.readouterr().out


def test_weekly_counts_per_axis(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, [c(f"X{i}", "1") for i in range(5)] + [c(f"Y{i}", "4") for i in range(5)])
    assert weekly.main(["--axes", "1,4", "--count", "4", "--force"]) == 0
    assert len(load_all(tmp_path)) == 4


def test_weekly_note_failure_keeps_paper(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, [c("A1", "1"), c("A2", "1")])

    def boom(root, methods, pid, client=None):
        raise RuntimeError("529 overloaded")
    monkeypatch.setattr(weekly, "ensure_notes", boom)
    assert weekly.main(["--axes", "1", "--count", "1", "--force"]) == 0
    papers = load_all(tmp_path)
    week = yaml.safe_load((tmp_path / "week.yml").read_text(encoding="utf-8"))
    assert [p.title for p in papers] == ["A1"] and week["paper_ids"] == [papers[0].id]


def test_weekly_tries_candidates_in_ranked_order(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, [c("First", "1"), c("Second", "1")])
    monkeypatch.setattr(weekly, "rank", lambda cands, axis, client=None: list(reversed(cands)))
    assert weekly.main(["--axes", "1", "--count", "1", "--force"]) == 0
    assert [p.title for p in load_all(tmp_path)] == ["Second"]
