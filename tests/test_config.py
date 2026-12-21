from datetime import date

from attention import config


def test_axes_for_week():
    assert config.axes_for_week(date(2027, 1, 4)) == ("1", "4")
    assert config.axes_for_week(date(2027, 1, 11)) == ("2", "3")


def test_axis_years():
    assert config.AXES["3"].year_from == 2020
    assert [config.AXES[k].year_from for k in ("1", "2", "4")] == [2023, 2023, 2023]


def test_only_axis4_allows_preprint():
    assert [k for k, a in config.AXES.items() if a.allow_preprint] == ["4"]


def test_axis_content_minimums():
    for k, a in config.AXES.items():
        assert len(a.queries_en) >= 3 and len(a.classics) >= 3
        if k in ("1", "2", "3"):
            assert len(a.queries_ko) >= 2
    assert config.AXES["4"].ext_label == "중3 정보 수업에서 가르치는 법"
    assert config.AXES["1"].ext_label == "내 연구·수업으로 넓히기"


def test_defaults():
    assert config.MODEL == "claude-opus-5-5"
    assert (config.MAX_PAGES, config.PER_WEEK) == (12, 2)
