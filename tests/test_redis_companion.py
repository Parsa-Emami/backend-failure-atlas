import json
import os
from pathlib import Path

import pytest

from backend_failure_atlas.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_missing_redis_binary_is_infra_not_a_violation(tmp_path, capsys):
    assert main(["--root", str(ROOT), "redis-verify", "--redis-bin", str(tmp_path)]) == 20
    capture = capsys.readouterr()
    assert not capture.out
    assert "infra_failure" in capture.err


def test_real_redis_companions_repeatable(capsys):
    bin_dir = os.environ.get("BFA_REDIS_BIN")
    if not bin_dir:
        pytest.skip("optional Redis fixture; set BFA_REDIS_BIN")
    args = ["--root", str(ROOT), "redis-verify", "--redis-bin", bin_dir]
    assert main(args) == 0
    initial = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == initial
    assert [r["outcome"] for r in initial] == ["invariant_violation", "invariant_holds"] * 2
    assert {r["engine"] for r in initial} == {"redis"}
    records = {(r["case_id"], r["variant"]): r["observed"] for r in initial}
    assert records["BFA-012", "broken"]["persistent"] is True
    assert records["BFA-012", "fixed"]["expiration_registered"] is True
    assert records["BFA-013", "fixed"] == {"second_holder_preserved": True, "third_acquired": False}


def test_redis_wrong_broken_observations_are_test_failure(monkeypatch):
    from contextlib import nullcontext
    from backend_failure_atlas import redis

    monkeypatch.setattr(redis, "server", lambda _bin: nullcontext(None))
    monkeypatch.setitem(redis.REDIS_CASES, "BFA-012", (
        lambda fixed, _: {"value": 1 if fixed else 3},
        lambda o: o["value"] == 1,
        {"value": 2},
    ))
    broken, fixed = redis.verify(Path("."), ("BFA-012",))
    assert (broken["outcome"], fixed["outcome"]) == ("test_failure", "invariant_holds")
