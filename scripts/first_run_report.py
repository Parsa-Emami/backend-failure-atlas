"""Format locally recorded BFA-001 results without uploading or running the lab."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

EXPECTED = {
    "broken": (10, "invariant_violation", 3),
    "fixed": (0, "invariant_holds", 1),
}


def check(path: Path, variant: str, exit_code: int) -> str:
    data = path.read_bytes()
    if len(data) > 16_384:
        raise ValueError("Unexpected evidence size")
    record = json.loads(data.decode("utf-8"))
    if not isinstance(record, dict) or not isinstance(record.get("observed"), dict):
        raise ValueError("Missing evidence")
    count = record["observed"].get("first_scope_effects")
    if (record.get("case_id") != "BFA-001" or record.get("variant") != variant
            or record.get("engine") != "sqlite" or type(record.get("schema_version")) is not int
            or record["schema_version"] != 1 or record.get("diagnostic") is not None
            or type(count) is not int or (exit_code, record.get("outcome"), count) != EXPECTED[variant]):
        raise ValueError("Unexpected observation")
    # Allowlist the report fields. A runner may have added private data to a fixture.
    return f"{variant.title()}: exit={exit_code} ; outcome={record['outcome']} ; first_scope_effects={count}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in EXPECTED:
        parser.add_argument(f"--{key}", required=True, type=Path)
        parser.add_argument(f"--{key}-exit", required=True, type=int)
    args = vars(parser.parse_args(argv))
    try:
        lines = [check(args[k], k, args[k + "_exit"]) for k in EXPECTED]
    except (ValueError, OSError, RecursionError):
        print("Could not match both observations. Report the first blocker manually in issue #7.")
        return 1
    print("Copy these two observations into the first-run template after checking them.")
    print(*lines, sep="\n")
    print("This does not verify independence, the environment or the source of the files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
