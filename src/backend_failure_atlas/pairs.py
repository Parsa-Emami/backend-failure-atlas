"""Validate the identity and verdict of a controlled broken/fixed comparison."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypeAlias

from .contracts import validate

EvidenceRecord: TypeAlias = Mapping[str, object]
RequestedCase: TypeAlias = tuple[str, str]
Variant: TypeAlias = Literal["broken", "fixed"]

VARIANTS: tuple[Variant, Variant] = ("broken", "fixed")
EXPECTED_OUTCOMES = ("invariant_violation", "invariant_holds")


def validate_pairs(
    root: Path,
    records: Sequence[EvidenceRecord],
    requested_cases: Sequence[RequestedCase],
) -> bool:
    """Validate complete, ordered pairs, then test the expected outcomes.

    Each requested case is a (case ID, engine) tuple. Malformed records raise
    instead of being displayed as evidence. Valid pairs with unexpected outcomes
    remain inspectable; callers must not treat a false result as a passing check.
    """
    if not requested_cases:
        raise ValueError("Evidence comparison requires at least one requested case")
    if len({case_id for case_id, _ in requested_cases}) != len(requested_cases):
        raise ValueError("Evidence comparison contains duplicate requested cases")

    expected = [
        (case_id, variant, engine)
        for case_id, engine in requested_cases
        for variant in VARIANTS
    ]
    if len(records) != len(expected):
        raise ValueError(
            f"Evidence comparison expected {len(expected)} records, got {len(records)}"
        )

    outcomes = []
    for record, identity in zip(records, expected, strict=True):
        validate(root, "evidence", record)
        if (record["case_id"], record["variant"], record["engine"]) != identity:
            case_id, variant, engine = identity
            raise ValueError(
                f"Evidence identity mismatch: expected {case_id} {variant} ({engine})"
            )
        outcomes.append(record["outcome"])
    return tuple(outcomes) == EXPECTED_OUTCOMES * len(requested_cases)
