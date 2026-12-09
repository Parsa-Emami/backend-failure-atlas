"""An offline cache freshness model for one synthetic catalog item."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CatalogReadModel:
    guard_inflight_fill: bool
    cached: tuple[int, str] | None = None
    last_invalidated_revision: int = 0

    def invalidate(self, revision: int) -> None:
        self.last_invalidated_revision = max(self.last_invalidated_revision, revision)
        if self.cached is None or self.cached[0] < self.last_invalidated_revision:
            self.cached = None

    def finish_fill(self, snapshot: tuple[int, str]) -> bool:
        revision, _ = snapshot
        if self.guard_inflight_fill:
            if revision < self.last_invalidated_revision:
                return False
            if self.cached is not None and revision < self.cached[0]:
                return False
        self.cached = snapshot
        return True

    def read(self, committed: tuple[int, str]) -> int:
        if self.cached is None:
            self.finish_fill(committed)
        assert self.cached is not None
        return self.cached[0]


def stale_cache_invalidation(fixed: bool) -> dict:
    model = CatalogReadModel(guard_inflight_fill=fixed)
    inflight_snapshot = (1, "draft catalog")
    committed = (2, "updated catalog")
    model.invalidate(committed[0])
    old_fill_accepted = model.finish_fill(inflight_snapshot)
    after_invalidation = model.read(committed)
    repeat = model.read(committed)
    return {
        "committed_revision": committed[0],
        "first_read_revision": after_invalidation,
        "repeat_read_revision": repeat,
        "old_fill_accepted": old_fill_accepted,
    }


def cache_freshness_holds(observation: dict) -> bool:
    return (
        observation["first_read_revision"]
        == observation["repeat_read_revision"]
        == observation["committed_revision"]
        and not observation["old_fill_accepted"]
    )
