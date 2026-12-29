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


def test_all_real_companions_repeatable(capsys):
    pg_bin = os.environ.get("BFA_PG_BIN")
    if not pg_bin:
        pytest.skip("optional PostgreSQL fixture; set BFA_PG_BIN to installed server binaries")
    root = Path(__file__).resolve().parents[1]
    args = ["--root", str(root), "postgres-verify", "--pg-bin", pg_bin]
    assert main(args) == 0
    initial = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == initial
    assert (len(initial), {item["engine"] for item in initial}) == (12, {"postgresql"})
    observed = {(item["case_id"], item["variant"]): item["observed"] for item in initial}
    assert observed["BFA-018", "broken"]["sequence"] == "1,2,4"
    assert observed["BFA-018", "fixed"]["sequence"] == "1,2,3,4"
    assert observed["BFA-001", "fixed"]["first_scope_effects"] == 1
    assert observed["BFA-002", "fixed"]["final"] == 118
    assert observed["BFA-003", "fixed"]["reserved"] == 1
    assert observed["BFA-005", "broken"]["foreground_sqlstate"] == "55P03"
    assert observed["BFA-006", "broken"] == {
        "cycle_observed": True, "deadlocks": 1, "operations_completed": 1, "row_effects": 2,
    }
    assert observed["BFA-006", "fixed"] == {
        "cycle_observed": False, "deadlocks": 0, "operations_completed": 2, "row_effects": 4,
    }


def test_wrong_broken_observations_are_test_failure(monkeypatch):
    from contextlib import nullcontext

    postgres = pytest.importorskip("backend_failure_atlas.postgres")
    monkeypatch.setattr(postgres, "cluster", lambda _pg_bin: nullcontext({}))
    case_id = "BFA-001"
    monkeypatch.setitem(postgres.POSTGRES_CASES, case_id, (
        lambda fixed, _conn: {"effects": 1 if fixed else 5},
        lambda observed: observed["effects"] == 1,
        {"effects": 2},
    ))
    broken, fixed = postgres.verify(Path("."), (case_id,))
    assert broken["outcome"] == "test_failure"
    assert fixed["outcome"] == "invariant_holds"



def test_postgres_companion_discovery_matches_executable_registry():
    pytest.importorskip("psycopg")
    from backend_failure_atlas.labs import POSTGRES_COMPANIONS
    from backend_failure_atlas.postgres import POSTGRES_CASES

    assert POSTGRES_COMPANIONS == set(POSTGRES_CASES)


def test_migration_window_classifier_rejects_false_evidence():
    postgres = pytest.importorskip("backend_failure_atlas.postgres")
    observed = {"arrival": "last", "batch": 9, "batches": 9, "updated": 257,
                "server_version_num": 160002, "lock_budget_ms": 100, "foreground_sqlstate": "55P03",
                "foreground_rows": 0, "control_rows": 1, "normalization_errors": 0, "total_rows": 258}
    assert postgres.window_outcome(observed, "last", False) == "invariant_violation"
    assert postgres.window_outcome(observed, "last", True) == "test_failure"
    for change in ({"foreground_sqlstate": "57014"}, {"foreground_rows": 1}, {"updated": 256},
                   {"batch": 8}, {"control_rows": 0}, {"normalization_errors": 1}, {"total_rows": 259}):
        assert postgres.window_outcome(observed | change, "last", False) == "test_failure"
    fixed = observed | {"foreground_sqlstate": "ok", "foreground_rows": 1, "total_rows": 259}
    assert postgres.window_outcome(fixed, "last", True) == "invariant_holds"
    assert postgres.window_outcome(fixed, "last", False) == "test_failure"


def test_migration_matrix_real_schedule_and_control(capsys):
    if not os.environ.get("BFA_PG_BIN"):
        pytest.skip("requires disposable PostgreSQL server tools")
    args = ["--root", str(Path(__file__).resolve().parents[1]), "postgres-migration",
            "--pg-bin", os.environ["BFA_PG_BIN"], "--matrix"]
    assert main(args) == 0
    records = json.loads(capsys.readouterr().out)
    assert len(records) == 6
    for index, (arrival, batch) in enumerate((("first", 1), ("middle", 5), ("last", 9))):
        broken, fixed = records[2*index:2*index+2]
        assert (broken["outcome"], fixed["outcome"]) == ("invariant_violation", "invariant_holds")
        for item, state, rows, served in ((broken, "55P03", 258, 0), (fixed, "ok", 259, 1)):
            observed = item["observed"]
            assert (observed["arrival"], observed["batch"], observed["batches"]) == (arrival, batch, 9)
            assert (observed["updated"], observed["normalization_errors"]) == (257, 0)
            assert (observed["foreground_sqlstate"], observed["total_rows"]) == (state, rows)
            assert (observed["control_rows"], observed["foreground_rows"]) == (1, served)
            if "BFA_PG_MAJOR" in os.environ:
                assert observed["server_version_num"] // 10000 == int(os.environ["BFA_PG_MAJOR"])
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == records
