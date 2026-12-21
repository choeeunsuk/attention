from attention import verify
from tests.test_summarize import fake_summary


def test_numbers_found():
    s = fake_summary().model_copy(update={"results": "정답률 80.1%, 표본 1,000명", "result_table": ["| a | 80.1 |"]})
    found, missing = verify.check_numbers(s, "accuracy 80.1 with n = 1000 students")
    assert set(found) >= {"80.1%", "1,000", "80.1"} and missing == []


def test_missing_number_marks_section():
    s = fake_summary().model_copy(update={"results": "효과크기 42.7", "result_table": ["| 머리 | 값 |", "| x | 42.7 |"]})
    found, missing = verify.check_numbers(s, "no such number here 12")
    assert missing == ["42.7"]
    assert verify.mark_unverified(s, missing) == ["결과", "| x | 42.7 |"]


def test_years_and_single_digits_ignored():
    s = fake_summary().model_copy(update={"results": "2023년 연구에서 3개 조건", "result_table": []})
    assert verify.check_numbers(s, "nothing") == ([], [])
