from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import NamedTemporaryFile

from jsonschema.exceptions import SchemaError, ValidationError
from yaml import YAMLError

from .contracts import catalog, validate
from .labs import ENGINE, LABS
from .pairs import VARIANTS, EvidenceRecord, Variant, validate_pairs

EXIT = {"invariant_holds": 0, "invariant_violation": 10, "infra_failure": 20, "test_failure": 30}


def evidence(case_id: str, variant: Variant) -> dict:
    workload, invariant = LABS[case_id]
    observed = {}
    detail = None
    try:
        observed = workload(variant == "fixed")
    except (sqlite3.Error, OSError) as exc:
        outcome, detail = "infra_failure", type(exc).__name__
    except Exception as exc:
        outcome, detail = "test_failure", type(exc).__name__
    else:
        try:
            result = invariant(observed)
            if type(result) is not bool:
                raise TypeError("Invariant must return bool")
            outcome = "invariant_holds" if result else "invariant_violation"
        except Exception as exc:
            outcome, detail = "test_failure", type(exc).__name__
    return {"schema_version": 1, "case_id": case_id, "variant": variant, "engine": ENGINE[case_id],
            "outcome": outcome, "observed": observed, "diagnostic": detail}


def write_atomic(path: Path, value: str) -> None:
    temporary = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent,
                                delete=False) as file:
            temporary = Path(file.name)
            file.write(value)
        os.replace(temporary, path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def print_provider_pairs(
    root: Path, records: Sequence[EvidenceRecord], selected: tuple[str, ...], engine: str
) -> int:
    accepted = validate_pairs(root, records, [(case_id, engine) for case_id in selected])
    print(json.dumps(records, indent=2, sort_keys=True))
    return 0 if accepted else 30


def validate_migration_matrix(
    root: Path, records: Sequence[EvidenceRecord], arrivals: dict[str, int]
) -> bool:
    """Each arrival requires its own ordered pair, including the expected batch."""
    if not arrivals or len(records) != 2 * len(arrivals):
        raise ValueError("Incomplete migration matrix")
    accepted = True
    for index, (arrival, batch) in enumerate(arrivals.items()):
        pair = records[2 * index : 2 * index + 2]
        accepted &= validate_pairs(root, pair, [("BFA-005", "postgresql")])
        for record in pair:
            observed = record["observed"]
            if (
                not isinstance(observed, dict)
                or observed.get("arrival") != arrival
                or type(observed.get("batch")) is not int
                or observed["batch"] != batch
            ):
                raise ValueError("Migration matrix window mismatch")
    return accepted


def default_root() -> Path:
    """Read the installed catalog or the editable checkout, independent of cwd."""
    module = Path(__file__).resolve()
    if module.parent.parent.name == "src" and not (module.parent / "data").exists():
        return module.parents[2]
    return module.parent / "data"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check synthetic backend-failure invariants.")
    parser.add_argument("--root", type=Path, default=default_root(), help="explicit case and schema checkout")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    run = sub.add_parser("run")
    run.add_argument("case_id", type=str.upper)
    run.add_argument("variant", choices=("broken", "fixed"))
    run.add_argument("--evidence", type=Path)
    verify = sub.add_parser("verify")
    verify.add_argument("case_id", nargs="?", type=str.upper)
    pg = sub.add_parser("postgres-migration", help="opt-in BFA-005 proof on a disposable PostgreSQL cluster")
    pg.add_argument("--pg-bin", type=Path, required=True)
    pg.add_argument("--matrix", action="store_true", help="observe writes in the first, middle and final batches")
    pg_verify = sub.add_parser("postgres-verify", help="verify database companions in a disposable PostgreSQL cluster")
    pg_verify.add_argument("case_id", type=str.upper, nargs="?")
    pg_verify.add_argument("--pg-bin", type=Path, required=True)
    redis_verify = sub.add_parser("redis-verify", help="verify companions in disposable Redis with no TCP")
    redis_verify.add_argument("case_id", type=str.upper, nargs="?")
    redis_verify.add_argument("--redis-bin", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        cases = catalog(args.root)
        if args.command == "list":
            for ident, case in cases.items():
                print(f'{ident}  {case["status"]:5}  {case["title"]}')
            return 0
        if args.command in ("postgres-migration", "postgres-verify"):
            try:
                from . import postgres
            except ModuleNotFoundError:
                print("infra_failure: install the optional postgres dependency group", file=sys.stderr)
                return 20
            try:
                case = "BFA-005" if args.command == "postgres-migration" else args.case_id
                if case is not None and case not in postgres.POSTGRES_CASES:
                    parser.error(f"case {case} has no PostgreSQL companion")
                selected = (case,) if case else tuple(postgres.POSTGRES_CASES)
                if args.command == "postgres-migration" and args.matrix:
                    records = postgres.migration_matrix(args.pg_bin)
                    accepted = validate_migration_matrix(args.root, records, postgres.ARRIVALS)
                    print(json.dumps(records, indent=2, sort_keys=True))
                    return 0 if accepted else 30
                else:
                    records = postgres.verify(args.pg_bin, selected)
            except (OSError, postgres.psycopg.Error, subprocess.SubprocessError) as exc:
                print(f"infra_failure: PostgreSQL fixture: {type(exc).__name__}: {exc}", file=sys.stderr)
                return 20
            except Exception as exc:
                print(f"test_failure: PostgreSQL fixture: {type(exc).__name__}: {exc}", file=sys.stderr)
                return 30
            return print_provider_pairs(args.root, records, selected, "postgresql")
        if args.command == "redis-verify":
            from . import redis
            if args.case_id is not None and args.case_id not in redis.REDIS_CASES:
                parser.error(f"case {args.case_id} has no Redis companion")
            selected = (args.case_id,) if args.case_id else tuple(redis.REDIS_CASES)
            try:
                records = redis.verify(args.redis_bin, selected)
            except (OSError, subprocess.SubprocessError) as exc:
                print(f"infra_failure: Redis fixture: {type(exc).__name__}: {exc}", file=sys.stderr)
                return 20
            except (ValueError, redis.RedisProtocolError) as exc:
                print(f"test_failure: Redis fixture: {type(exc).__name__}: {exc}", file=sys.stderr)
                return 30
            return print_provider_pairs(args.root, records, selected, "redis")
        if args.case_id is not None and args.case_id not in LABS:
            parser.error(f"case {args.case_id} is not executable")
        if args.command == "run":
            record = evidence(args.case_id, args.variant)
            validate(args.root, "evidence", record)
            output = json.dumps(record, indent=2, sort_keys=True)
            if args.evidence:
                write_atomic(args.evidence, output + "\n")
            print(output)
            return EXIT[record["outcome"]]
        success = True
        for ident in ([args.case_id] if args.case_id else sorted(LABS)):
            records = [evidence(ident, variant) for variant in VARIANTS]
            success &= validate_pairs(args.root, records, [(ident, ENGINE[ident])])
            outcomes = [record["outcome"] for record in records]
            print(f"{ident}: {outcomes[0]} → {outcomes[1]}")
        return 0 if success else 30
    except (OSError, sqlite3.Error) as exc:
        print(f"infra_failure: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 20
    except (SchemaError, ValidationError, ValueError, YAMLError) as exc:
        print(f"test_failure: {exc}", file=sys.stderr)
        return 30


if __name__ == "__main__":
    raise SystemExit(main())
