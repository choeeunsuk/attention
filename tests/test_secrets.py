from attention.secrets import load_env, scrub


def test_scrub_hides_keys(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-123")
    out = scrub("err sk-test-123 key=abc api_key=zz sk-ant-api03-XYZ")
    assert "sk-test-123" not in out and "abc" not in out and "zz" not in out and "XYZ" not in out


def test_load_env_sets_without_print(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("KCI_API_KEY", raising=False)
    f = tmp_path / ".env"
    f.write_text('KCI_API_KEY="k-1"\n# c\n', encoding="utf-8")
    load_env(f)
    import os
    assert os.environ["KCI_API_KEY"] == "k-1"
    assert capsys.readouterr().out == ""
