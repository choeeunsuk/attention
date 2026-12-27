import random

from attention import select
from attention.sources import Candidate
from tests.test_store import sample


def cand(title, year=2024, doi=None, arxiv_id=None, pdf=None, preprint=False, source="openalex", classic=False):
    return Candidate(title=title, authors="A", venue="V", year=year, doi=doi, arxiv_id=arxiv_id,
                     url="u", abstract="abs " * 30, pdf_url=pdf, is_preprint=preprint, source=source,
                     is_classic=classic)


def patch_sources(monkeypatch, oa=(), ax=(), kc=(), kci_error=False, classics=()):
    monkeypatch.setattr(select.openalex, "search", lambda q, y, limit=25, lang=None: list(oa) if lang is None else [])
    monkeypatch.setattr(select.arxiv, "search", lambda q, y, limit=25: list(ax))

    def k(key, q, y, limit=25):
        if kci_error:
            raise RuntimeError("blocked key=secret")
        return list(kc)
    monkeypatch.setattr(select.kci, "search", k)
    monkeypatch.setattr(select, "fetch_classic", lambda ref: next((c for c in classics if ref.endswith(c.doi or c.arxiv_id or "?")), None))


def test_pick_filters_year_and_preprint(monkeypatch):
    patch_sources(monkeypatch, oa=[cand("Old", year=2021, doi="10.1/old"), cand("Good", doi="10.1/good"),
                                   cand("Pre", doi="10.1/pre", preprint=True)])
    got = [c.title for c in select.pick("1", [], kci_key=None, rng=random.Random(0))]
    assert got == ["Good"]
    patch_sources(monkeypatch, ax=[cand("Arx", arxiv_id="2501.00001", preprint=True, source="arxiv")])
    got4 = [c.title for c in select.pick("4", [], kci_key=None, rng=random.Random(0))]
    assert "Arx" in got4


def test_pick_skips_same_title_different_id(monkeypatch):
    existing = [sample(id="arxiv-2501-00001", title="Coding With AI: A Study")]
    patch_sources(monkeypatch, oa=[cand("Coding with AI — a study", doi="10.1/pub"), cand("Other", doi="10.1/o")])
    got = [c.title for c in select.pick("2", existing, kci_key=None, rng=random.Random(0))]
    assert got == ["Other"]


def test_pick_skips_existing_id(monkeypatch):
    existing = [sample(id="doi-10-1-o", title="x")]
    patch_sources(monkeypatch, oa=[cand("Other", doi="10.1/o"), cand("New", doi="10.1/n")])
    assert [c.title for c in select.pick("2", existing, kci_key=None, rng=random.Random(0))] == ["New"]


def test_pick_prefers_pdf(monkeypatch):
    patch_sources(monkeypatch, oa=[cand("NoPdf", doi="10.1/a"), cand("Pdf", doi="10.1/b", pdf="http://x/b.pdf")])
    assert [c.title for c in select.pick("1", [], kci_key=None, rng=random.Random(0))][0] == "Pdf"


def test_pick_continues_when_kci_fails(monkeypatch, capsys):
    patch_sources(monkeypatch, oa=[cand("OA", doi="10.1/a")], kci_error=True)
    got = [c.title for c in select.pick("3", [], kci_key="secret", rng=random.Random(0))]
    assert got == ["OA"]
    assert "secret" not in capsys.readouterr().out


def test_pick_mixes_classic_only_when_axis_has_none(monkeypatch):
    classic = cand("Computational thinking", year=2006, doi="10.1145/1118178.1118215", classic=True)
    patch_sources(monkeypatch, oa=[cand("New", doi="10.1/n")], classics=[classic])
    got = [c.title for c in select.pick("3", [], kci_key=None, rng=random.Random(0))]
    assert "Computational thinking" in got
    have_classic = [sample(id="doi-10-9-9", axis="3", kind="본류", title="Old classic")]
    got2 = [c.title for c in select.pick("3", have_classic, kci_key=None, rng=random.Random(0))]
    assert "Computational thinking" not in got2


def test_gather_searches_openalex_in_korean_without_kci(monkeypatch):
    from attention import config, select
    seen = []
    monkeypatch.setattr(select.openalex, "search", lambda q, y, lang=None: seen.append((q, lang)) or [])
    monkeypatch.setattr(select.arxiv, "search", lambda q, y: [])
    select._gather(config.AXES["3"], kci_key=None)
    assert ("컴퓨팅 사고력", "ko") in seen
    assert all(lang is None for q, lang in seen if q in config.AXES["3"].queries_en)
