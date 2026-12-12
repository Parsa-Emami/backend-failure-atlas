"""Test exact outcomes, not just intended Boolean directions."""
import pytest

from backend_failure_atlas.cli import evidence
from backend_failure_atlas.expanded_labs import ADDITIONAL_LABS


CASES = [
    ("BFA-011", "origin_loads", 6, 1),
    ("BFA-012", "remaining", 1, 0),
    ("BFA-013", "second_holder_preserved", False, True),
    ("BFA-014", "effects", 0, 1),
    ("BFA-015", "processed_good", 0, 1),
    ("BFA-016", "revision", 1, 2),
    ("BFA-017", "writer_reads", 1, 2),
    ("BFA-018", "sequence", "1,2,4", "1,2,3,4"),
    ("BFA-019", "available", 1, 2),
    ("BFA-020", "sequence", "ac", "abc"),
]


@pytest.mark.parametrize("case_id, metric, before, after", CASES)
def test_expected_offline_schedule(case_id, metric, before, after):
    broken, fixed = (evidence(case_id, variant) for variant in ("broken", "fixed"))
    assert (broken["outcome"], fixed["outcome"]) == ("invariant_violation", "invariant_holds")
    assert (broken["engine"], fixed["engine"]) == ("simulation", "simulation")
    assert (broken["observed"][metric], fixed["observed"][metric]) == (before, after)
    assert broken == evidence(case_id, "broken")
    assert fixed == evidence(case_id, "fixed")


def test_expected_cases_cover_every_new_model():
    assert {row[0] for row in CASES} == set(ADDITIONAL_LABS)
