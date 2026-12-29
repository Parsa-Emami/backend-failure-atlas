"""Structural regressions for evidence pairs produced by trusted local fixtures."""

import json
from pathlib import Path

import pytest

from backend_failure_atlas import redis
from backend_failure_atlas.cli import evidence, main, validate_migration_matrix
from backend_failure_atlas.pairs import validate_pairs

ROOT = Path(__file__).resolve().parents[1]
PORTABLE = [("BFA-001", "sqlite")]
REDIS = [("BFA-012", "redis")]


def records():
    return [evidence("BFA-001", "broken"), evidence("BFA-001", "fixed")]


def test_complete_pair_and_well_formed_failed_verdict():
    pair = records()
    assert validate_pairs(ROOT, pair, PORTABLE)
    pair[1]["outcome"] = "invariant_violation"
    assert not validate_pairs(ROOT, pair, PORTABLE)


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("engine", "postgresql"),
        ("case_id", "BFA-002"),
        ("variant", "broken"),
    ],
)
def test_schema_valid_but_wrong_identity_fails(field, replacement):
    pair = records()
    pair[1][field] = replacement
    with pytest.raises(ValueError, match="Evidence identity mismatch"):
        validate_pairs(ROOT, pair, PORTABLE)


@pytest.mark.parametrize("options", [[], [("BFA-001", "sqlite")] * 2])
def test_empty_or_duplicated_requests_are_not_success(options):
    with pytest.raises(ValueError, match="requires|duplicate"):
        validate_pairs(ROOT, records(), options)


@pytest.mark.parametrize("select", [lambda pair: pair[:1], lambda pair: pair + pair])
def test_wrong_pair_cardinality_fails(select):
    with pytest.raises(ValueError, match="expected 2 records"):
        validate_pairs(ROOT, select(records()), PORTABLE)


def test_redis_command_keeps_bad_verdict_inspectable_but_rejects_bad_identity(
    monkeypatch, capsys
):
    pair = [dict(item, engine="redis", case_id="BFA-012") for item in records()]
    args = ["--root", str(ROOT), "redis-verify", "BFA-012", "--redis-bin", "."]
    monkeypatch.setattr(redis, "verify", lambda *_: pair)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == pair

    assert validate_pairs(ROOT, pair, REDIS)
    pair[1]["outcome"] = "invariant_violation"
    assert main(args) == 30
    assert json.loads(capsys.readouterr().out) == pair

    pair[1]["case_id"] = "BFA-013"
    assert main(args) == 30
    streams = capsys.readouterr()
    assert streams.out == ""
    assert "Evidence identity mismatch" in streams.err


def test_migration_matrix_requires_every_window_once_and_in_order():
    arrivals = {"first": 1, "middle": 5, "last": 9}
    matrix = [
        dict(
            item,
            engine="postgresql",
            case_id="BFA-005",
            observed={"arrival": arrival, "batch": batch},
        )
        for arrival, batch in arrivals.items()
        for item in records()
    ]
    assert validate_migration_matrix(ROOT, matrix, arrivals)
    for bad in (matrix[:4], matrix[:2] * 3, matrix[2:] + matrix[:2]):
        with pytest.raises(ValueError, match="matrix"):
            validate_migration_matrix(ROOT, bad, arrivals)
    matrix[0]["outcome"] = "test_failure"
    matrix[0]["diagnostic"] = "UnexpectedMigrationWindow"
    assert not validate_migration_matrix(ROOT, matrix, arrivals)
    matrix[-1]["observed"]["batch"] = True
    with pytest.raises(ValueError, match="window"):
        validate_migration_matrix(ROOT, matrix, arrivals)
