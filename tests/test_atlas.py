from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from jsonschema.exceptions import ValidationError
import pytest

from backend_failure_atlas.cli import evidence, main
from backend_failure_atlas.contracts import catalog, validate
from backend_failure_atlas.labs import LABS

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(("case_id", "broken", "fixed"), [
    ("BFA-001", ("first_scope_effects", 3), ("first_scope_effects", 1)),
    ("BFA-002", ("final", 111), ("final", 118)),
    ("BFA-003", ("reserved", 2), ("reserved", 1)),
    ("BFA-004", ("retry_attempts", 39), ("retry_attempts", 6)),
    ("BFA-005", ("foreground_write_served", False), ("foreground_write_served", True)),
    ("BFA-006", ("operations_completed", 0), ("operations_completed", 2)),
    ("BFA-007", ("first_message_effects", 2), ("first_message_effects", 1)),
    ("BFA-008", ("delivered_events", 0), ("delivered_events", 1)),
    ("BFA-009", ("max_queue_wait_ms", 12), ("max_queue_wait_ms", 4)),
])
def test_same_invariant_and_determinism(case_id, broken, fixed):
    for variant, outcome, fact in (("broken","invariant_violation",broken),
                                   ("fixed","invariant_holds",fixed)):
        sample = evidence(case_id, variant)
        assert sample["outcome"] == outcome
        assert sample["observed"][fact[0]] == fact[1]
        validate(ROOT, "evidence", sample)
        assert all(evidence(case_id, variant) == sample for _ in range(9))


@pytest.mark.parametrize(("failure", "outcome", "code"), [
    (sqlite3.OperationalError, "infra_failure", 20),
    (PermissionError, "infra_failure", 20),
    (AssertionError, "test_failure", 30),
    (ValueError, "test_failure", 30),
])
def test_unexpected_failure_is_not_valid_reproduction(monkeypatch, failure, outcome, code, capsys):
    calls = []
    def faulty(_fixed):
        raise failure("not the invariant")
    def predicate(_facts):
        calls.append(True)
        return False
    monkeypatch.setitem(LABS, "BFA-001", (faulty, predicate))
    assert main(["--root", str(ROOT), "run", "BFA-001", "broken"]) == code
    assert json.loads(capsys.readouterr().out)["outcome"] == outcome
    assert main(["--root", str(ROOT), "verify", "BFA-001"]) == 30
    assert not calls


def test_predicate_error_is_distinct(monkeypatch):
    monkeypatch.setitem(LABS, "BFA-001", (lambda _: {"a": 1}, lambda o: o["missing"]))
    assert evidence("BFA-001", "broken")["outcome"] == "test_failure"


@pytest.mark.parametrize(("variant", "code", "outcome", "effects"), [
    ("broken", 10, "invariant_violation", 3),
    ("fixed", 0, "invariant_holds", 1),
])
def test_installed_cli_evidence(tmp_path, variant, code, outcome, effects):
    path = tmp_path / "case.json"
    executable = Path(sys.executable).with_name("bfa.exe" if sys.platform == "win32" else "bfa")
    run = subprocess.run([str(executable), "run", "BFA-001", variant, "--evidence", str(path)],
                         cwd=ROOT, text=True, encoding="utf-8", capture_output=True)
    assert run.returncode == code, run.stderr
    record = json.loads(run.stdout)
    assert record == json.loads(path.read_text(encoding="utf-8"))
    assert record["case_id"] == "BFA-001"
    assert record["variant"] == variant
    assert record["outcome"] == outcome
    assert record["observed"]["first_scope_effects"] == effects


@pytest.mark.parametrize("field", ["summary", "references", "invariant", "workload", "recipe"])
def test_required_case_fields(field):
    data = catalog(ROOT)["BFA-001"]
    del data[field]
    with pytest.raises(ValidationError):
        validate(ROOT, "case", data)


@pytest.mark.parametrize(("field", "value"), [
    ("references", [{"title": "link", "url": "javascript:alert(1)"}]),
    ("references", [{"url": "https://example.com/"}]),
    ("recipe", {"tradeoff": "just one field"}),
    ("invariant", {"statement":"claim", "metric":"number", "other":1}),
    ("workload", []),
])
def test_nested_case_validation(field,value):
    data = catalog(ROOT)["BFA-001"]
    data[field] = value
    with pytest.raises(ValidationError):
        validate(ROOT, "case", data)


def test_empty_violation_is_not_supported_evidence():
    data = evidence("BFA-001", "broken")
    data["observed"] = {}
    with pytest.raises(ValidationError):
        validate(ROOT, "evidence", data)


def test_fixed_payment_checks_payload_and_namespace():
    data = evidence("BFA-001", "fixed")["observed"]
    assert data == {"first_scope_effects":1, "other_scope_effects":1, "replay":"replayed",
                    "payload_mismatch":"conflict"}


def test_cli_io_failure(tmp_path):
    assert main(["--root", str(ROOT), "run", "BFA-001", "fixed",
                 "--evidence", str(tmp_path / "absent" / "result.json")]) == 20


def test_readme_lists_every_ready_case():
    readme = (ROOT / "README.md").read_text()
    for case in catalog(ROOT).values():
        if case["status"] == "ready":
            assert f'cases/{case["id"].lower()}-{case["slug"]}/case.yaml' in readme


@pytest.mark.parametrize("case_id", sorted(LABS))
def test_release_repeatability(case_id):
    for variant, outcome in (("broken", "invariant_violation"), ("fixed", "invariant_holds")):
        first = evidence(case_id, variant)
        assert first["outcome"] == outcome
        validate(ROOT, "evidence", first)
        assert all(evidence(case_id, variant) == first for _ in range(9))
