from backend_failure_atlas.cli import main


def test_default_catalog_does_not_use_unrelated_working_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "cases").mkdir()
    (tmp_path / "schemas").mkdir()
    assert main(["verify", "BFA-001"]) == 0
    assert "BFA-001: invariant_violation → invariant_holds" in capsys.readouterr().out
    assert main(["--root", str(tmp_path), "verify", "BFA-001"]) == 30
    assert "test_failure" in capsys.readouterr().err
