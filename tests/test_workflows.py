from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def _load(name):
    data = yaml.safe_load((WF / name).read_text(encoding="utf-8"))
    # yaml 1.1은 키 «on»을 True로 읽는다
    data["on"] = data.pop(True, data.get("on"))
    return data


def test_workflows_parse():
    w = _load("weekly.yml")
    crons = [c["cron"] for c in w["on"]["schedule"]]
    assert crons == ["0 20 * * 5", "0 20 * * 6"]
    assert set(w["on"]["workflow_dispatch"]["inputs"]) == {"axes", "count", "force"}
    assert w["permissions"]["contents"] == "write"
    assert w["concurrency"]["group"] == "weekly"
    steps = " ".join(str(s.get("run", "")) for s in w["jobs"]["read"]["steps"])
    assert "pytest -q" in steps and "python -m attention.weekly" in steps

    b = _load("build.yml")
    paths = b["on"]["push"]["paths"]
    assert set(paths) == {"papers/**", "notes/**", "concepts.yml"}
    assert not any(p.startswith("docs") for p in paths)   # 자기 커밋으로 다시 돌지 않게
    assert b["permissions"]["contents"] == "write"


def test_no_secret_echo():
    for f in WF.glob("*.yml"):
        text = f.read_text(encoding="utf-8")
        assert "echo $ANTHROPIC" not in text and "echo ${{ secrets" not in text
        for line in text.splitlines():
            if "secrets." in line:
                assert line.strip().split(":")[0] in {"ANTHROPIC_API_KEY", "KCI_API_KEY", "OPENALEX_API_KEY"}


def test_push_rebases_first():
    for name in ("weekly.yml", "build.yml"):
        text = (WF / name).read_text(encoding="utf-8")
        assert "git pull --rebase" in text, name
