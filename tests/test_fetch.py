from io import BytesIO

from pypdf import PdfReader

from attention import fetch
from tests.pdfmaker import make_pdf
from tests.test_select import cand


class Resp:
    def __init__(self, content, ctype):
        self.content, self.status_code, self.headers = content, 200, {"Content-Type": ctype}

    def raise_for_status(self):
        pass


def patch_get(monkeypatch, content, ctype="application/pdf"):
    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: Resp(content, ctype))


def pages(pdf):
    return len(PdfReader(BytesIO(pdf)).pages)


def test_no_pdf_is_abstract_only():
    c = cand("T", doi="10.1/a")
    ft = fetch.get_fulltext(c, "2027-01-09")
    assert ft.pdf is None and ft.read_scope == "초록만" and ft.text == c.abstract
    assert ft.checked.startswith("2027-01-09") and "초록" in ft.checked


def test_html_instead_of_pdf_falls_back_to_abstract(monkeypatch):
    patch_get(monkeypatch, b"<html>login</html>", "application/pdf")
    ft = fetch.get_fulltext(cand("T", doi="10.1/a", pdf="https://x/a.pdf"), "2027-01-09")
    assert ft.read_scope == "초록만" and ft.pdf is None


def test_download_error_falls_back_to_abstract(monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(fetch.requests, "get", boom)
    assert fetch.get_fulltext(cand("T", pdf="https://x/a.pdf"), "2027-01-09").read_scope == "초록만"


def test_pdf_cut_at_references_is_full(monkeypatch):
    body = [f"Body page {i} result 42.7" for i in range(1, 9)] + ["Discussion\nReferences\nSmith 2020"] + ["Appendix"] * 6
    patch_get(monkeypatch, make_pdf(body))
    ft = fetch.get_fulltext(cand("T", pdf="https://x/a.pdf"), "2027-01-09")
    assert ft.read_scope == "원문" and pages(ft.pdf) == 9
    assert "42.7" in ft.text and "Appendix" not in ft.text
    assert "1~9쪽" in ft.checked


def test_pdf_longer_than_max_is_partial(monkeypatch):
    patch_get(monkeypatch, make_pdf([f"Page {i}" for i in range(1, 21)] + ["References"]))
    ft = fetch.get_fulltext(cand("T", pdf="https://x/a.pdf"), "2027-01-09")
    assert ft.read_scope == "일부 원문" and pages(ft.pdf) == 12
    assert "1~12쪽" in ft.checked and "21쪽" in ft.checked


def test_short_pdf_without_references_is_full(monkeypatch):
    patch_get(monkeypatch, make_pdf(["One", "Two", "Three"]))
    ft = fetch.get_fulltext(cand("T", pdf="https://x/a.pdf"), "2027-01-09")
    assert ft.read_scope == "원문" and pages(ft.pdf) == 3


def test_no_pdf_and_no_abstract_is_rejected():
    import pytest
    from attention.fetch import NoTextError
    c = cand("Bloom 1984", doi="10.3102/0013189X013006004")
    c.pdf_url, c.abstract = None, ""
    with pytest.raises(NoTextError):
        fetch.get_fulltext(c, "2027-01-09")
