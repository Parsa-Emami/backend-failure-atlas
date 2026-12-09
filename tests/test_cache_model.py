from pathlib import Path

from backend_failure_atlas.cache_model import CatalogReadModel, cache_freshness_holds, stale_cache_invalidation
from backend_failure_atlas.cli import evidence
from backend_failure_atlas.contracts import validate

ROOT = Path(__file__).resolve().parents[1]


def test_same_schedule_stale_and_corrected():
    for _ in range(10):
        assert stale_cache_invalidation(False) == {
            "committed_revision": 2, "first_read_revision": 1, "repeat_read_revision": 1,
            "old_fill_accepted": True,
        }
        assert stale_cache_invalidation(True) == {
            "committed_revision": 2, "first_read_revision": 2, "repeat_read_revision": 2,
            "old_fill_accepted": False,
        }
    assert not cache_freshness_holds(stale_cache_invalidation(False))
    assert cache_freshness_holds(stale_cache_invalidation(True))


def test_reordered_invalidations_and_fills_cannot_regress_cache():
    model = CatalogReadModel(guard_inflight_fill=True)
    model.invalidate(3)
    model.invalidate(2)
    assert not model.finish_fill((2, "stale"))
    assert model.finish_fill((4, "latest"))
    assert not model.finish_fill((3, "out of order"))
    assert model.read((4, "latest")) == 4


def test_registered_evidence_uses_shared_invariant():
    for kind, result in (("broken", "invariant_violation"), ("fixed", "invariant_holds")):
        record = evidence("BFA-010", kind)
        assert record["outcome"] == result
        assert record["engine"] == "simulation"
        validate(ROOT, "evidence", record)
