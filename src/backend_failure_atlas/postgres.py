"""Opt-in migration proof on a disposable PostgreSQL Unix socket."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import psycopg

LOCK_BUDGET_MS = 100


@contextmanager
def cluster(pg_bin: Path):
    """Only accepts a binary directory, never a connection to an existing DB."""
    binaries = {name: pg_bin.resolve() / name for name in ("initdb", "pg_ctl", "postgres")}
    for path in binaries.values():
        if not path.is_file():
            raise FileNotFoundError(path)
    with TemporaryDirectory(prefix="bfa-pg-", dir="/tmp") as temp:
        root = Path(temp)
        data = root / "data"
        subprocess.run([binaries["initdb"], "-D", data, "-U", "atlas", "--auth=trust",
                        "--no-locale", "--encoding=UTF8"], check=True,
                       timeout=45, capture_output=True)
        control = [binaries["pg_ctl"], "-D", data]
        try:
            subprocess.run(
                [*control, "-w", "-t", "15", "-l", root / "postgres.log", "-p",
                 binaries["postgres"], "-o", f"-c listen_addresses='' -k {root} -p 55432", "start"],
                check=True, timeout=20, capture_output=True,
            )
            # No TCP listener. The only accessible socket lives in a mode-0700 directory.
            yield {"host": temp, "port": 55432, "dbname": "postgres", "user": "atlas",
                   "connect_timeout": 3, "options": "-c statement_timeout=3000"}
        finally:
            if (data / "postmaster.pid").exists():
                subprocess.run([*control, "-w", "-t", "10", "-m", "immediate", "stop"],
                               check=True, timeout=15, capture_output=True)


def migration(fixed: bool, connect: dict) -> dict:
    with psycopg.connect(**connect, autocommit=True) as ddl, psycopg.connect(
        **connect, autocommit=True
    ) as live:
        ddl.execute("DROP TABLE IF EXISTS events")
        ddl.execute("CREATE TABLE events (id bigint GENERATED ALWAYS AS IDENTITY, "
                    "value text NOT NULL, normalized text)")
        ddl.execute("INSERT INTO events(value) VALUES ('one'), ('two'), ('three')")
        live.execute(f"SET lock_timeout = '{LOCK_BUDGET_MS}ms'")
        with ddl.transaction():
            if fixed:
                ddl.execute("UPDATE events SET normalized=upper(value) WHERE id=1")
            else:
                ddl.execute("LOCK TABLE events IN ACCESS EXCLUSIVE MODE")
                ddl.execute("UPDATE events SET normalized=upper(value)")
            try:
                live.execute("INSERT INTO events(value,normalized) VALUES ('four','FOUR')")
                state = "ok"
            except psycopg.errors.LockNotAvailable as exc:
                # The statement asks PostgreSQL to wait up to lock_timeout.
                # A connection error or statement_timeout is not this evidence.
                state = exc.sqlstate
        if fixed:
            for row_id in (2, 3):
                with ddl.transaction():
                    ddl.execute("UPDATE events SET normalized=upper(value) WHERE id=%s", (row_id,))
        missing, mismatched, rows = ddl.execute(
            "SELECT count(*) FILTER (WHERE normalized IS NULL), "
            "count(*) FILTER (WHERE normalized IS DISTINCT FROM upper(value)), count(*) FROM events"
        ).fetchone()
    return {"foreground_sqlstate": state, "foreground_write_served": state == "ok",
            "unbackfilled_rows": missing, "normalization_errors": mismatched,
            "total_rows": rows, "lock_budget_ms": LOCK_BUDGET_MS}


def check(record: dict) -> bool:
    return (record["foreground_write_served"] is True and record["unbackfilled_rows"] == 0
            and record["normalization_errors"] == 0 and record["total_rows"] == 4)


def proof(pg_bin: Path) -> list[dict]:
    with cluster(pg_bin) as connection:
        results = []
        for variant in ("broken", "fixed"):
            observed = migration(variant == "fixed", connection)
            outcome = "invariant_holds" if check(observed) else "invariant_violation"
            diagnostic = None
            if variant == "broken" and not (
                observed["foreground_sqlstate"] == "55P03"
                and observed["total_rows"] == 3
                and observed["unbackfilled_rows"] == observed["normalization_errors"] == 0
            ):
                # No false positive from a missing row caused by another regression.
                outcome, diagnostic = "test_failure", "UnexpectedBrokenObservation"
            results.append({"schema_version": 1, "case_id": "BFA-005", "engine": "postgresql",
                            "variant": variant, "outcome": outcome, "observed": observed,
                            "diagnostic": diagnostic})
    return results
