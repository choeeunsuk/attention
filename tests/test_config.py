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


def test_queries_point_at_teacher_interest():
    from attention import config
    q1 = " ".join(config.AXES["1"].queries_en).lower()
    assert "secondary" in q1 or "middle school" in q1 or "k-12" in q1
    assert any("agent" in q for q in config.AXES["4"].queries_en)
    assert "바이브 코딩" in config.AXES["2"].queries_ko
    assert config.RANK_POOL > config.CANDIDATES_PER_AXIS
