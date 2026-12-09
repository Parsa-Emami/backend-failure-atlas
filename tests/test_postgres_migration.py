import json
import os
from pathlib import Path

import pytest

from backend_failure_atlas.cli import main


def test_real_postgres_migration(capsys):
    pg_bin = os.environ.get("BFA_PG_BIN")
    if not pg_bin:
        pytest.skip("optional PostgreSQL fixture; set BFA_PG_BIN to installed server binaries")
    root = Path(__file__).resolve().parents[1]
    assert main(["--root", str(root), "postgres-migration", "--pg-bin", pg_bin]) == 0
    broken, fixed = json.loads(capsys.readouterr().out)
    assert broken["engine"] == fixed["engine"] == "postgresql"
    assert broken["outcome"] == "invariant_violation"
    assert broken["observed"]["foreground_sqlstate"] == "55P03"
    assert broken["observed"]["total_rows"] == 3
    assert fixed["outcome"] == "invariant_holds"
    assert fixed["observed"]["foreground_sqlstate"] == "ok"
    assert fixed["observed"]["total_rows"] == 4
    assert broken["observed"]["unbackfilled_rows"] == fixed["observed"]["unbackfilled_rows"] == 0
    assert broken["observed"]["lock_budget_ms"] == fixed["observed"]["lock_budget_ms"] == 100


def test_pg_missing_binaries_are_not_evidence(tmp_path,capsys):
    pytest.importorskip("psycopg")
    root = Path(__file__).resolve().parents[1]
    assert main(["--root", str(root), "postgres-migration", "--pg-bin", str(tmp_path)]) == 20
    output = capsys.readouterr()
    assert "infra_failure" in output.err
    assert not output.out
