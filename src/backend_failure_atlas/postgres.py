"""Opt-in database proofs on a disposable PostgreSQL Unix socket."""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import psycopg

from .expanded_labs import page_result
from .labs import LABS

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



BACKFILL_ROWS = 257
BATCH_SIZE = 32
BATCHES = (BACKFILL_ROWS + BATCH_SIZE - 1) // BATCH_SIZE
ARRIVALS = {"first": 1, "middle": (BATCHES + 1) // 2, "last": BATCHES}


def _migration_window(fixed: bool, connect: dict, arrival: str) -> dict:
    """Pause inside a known batch, then observe a separate writer and a post-commit control."""
    target = ARRIVALS[arrival]
    with two_sessions(connect) as (ddl, live):
        ddl.execute("DROP TABLE IF EXISTS bfa_windows")
        ddl.execute("CREATE TABLE bfa_windows (id integer PRIMARY KEY, payload text NOT NULL, normalized text)")
        ddl.execute("INSERT INTO bfa_windows SELECT i, 'row-' || i, NULL "
                    "FROM generate_series(1, %s::integer) AS s(i)", (BACKFILL_ROWS,))
        live.execute(f"SET lock_timeout = '{LOCK_BUDGET_MS}ms'")
        updated = 0
        # Keep the unsafe lock for the full backfill. The fixed path commits each range.
        with (nullcontext() if fixed else ddl.transaction()):
            if not fixed:
                ddl.execute("LOCK TABLE bfa_windows IN ACCESS EXCLUSIVE MODE")
            for batch in range(1, BATCHES + 1):
                with (ddl.transaction() if fixed else nullcontext()):
                    updated += ddl.execute(
                        "UPDATE bfa_windows SET normalized=upper(payload) WHERE id BETWEEN %s AND %s",
                        ((batch - 1) * BATCH_SIZE + 1, min(batch * BATCH_SIZE, BACKFILL_ROWS)),
                    ).rowcount
                    if batch == target:
                        try:
                            live.execute("INSERT INTO bfa_windows VALUES (0, 'foreground', 'FOREGROUND')")
                            state = "ok"
                        except psycopg.errors.LockNotAvailable as exc:
                            state = exc.sqlstate
        # A healthy second writer must still work after either transaction ends.
        live.execute("INSERT INTO bfa_windows VALUES (-1, 'control', 'CONTROL')")
        rows, foreground, control, errors = ddl.execute(
            "SELECT count(*), count(*) FILTER (WHERE id=0 AND payload='foreground'), "
            "count(*) FILTER (WHERE id=-1 AND payload='control'), "
            "count(*) FILTER (WHERE normalized IS DISTINCT FROM upper(payload)) FROM bfa_windows"
        ).fetchone()
        return {"arrival": arrival, "batch": target, "batches": BATCHES, "updated": updated,
                "server_version_num": ddl.info.server_version, "lock_budget_ms": LOCK_BUDGET_MS,
                "foreground_sqlstate": state, "foreground_rows": foreground, "control_rows": control,
                "normalization_errors": errors, "total_rows": rows}


def window_outcome(observed: dict, arrival: str, fixed: bool) -> str:
    """Both variants must first prove the complete workload and control observation."""
    if (observed["arrival"] != arrival or observed["batch"] != ARRIVALS[arrival]
            or observed["batches"] != BATCHES or observed["updated"] != BACKFILL_ROWS
            or observed["lock_budget_ms"] != LOCK_BUDGET_MS or observed["control_rows"] != 1
            or observed["normalization_errors"] != 0 or observed["server_version_num"] <= 0):
        return "test_failure"
    result = (observed["foreground_sqlstate"], observed["foreground_rows"], observed["total_rows"])
    if result == ("ok", 1, BACKFILL_ROWS + 2):
        return "invariant_holds" if fixed else "test_failure"
    if result == ("55P03", 0, BACKFILL_ROWS + 1) and not fixed:
        return "invariant_violation"
    return "test_failure"


def migration_matrix(pg_bin: Path) -> list[dict]:
    results = []
    with cluster(pg_bin) as connection:
        for arrival in ARRIVALS:
            for fixed in (False, True):
                observed = _migration_window(fixed, connection, arrival)
                outcome = window_outcome(observed, arrival, fixed)
                results.append({"schema_version": 1, "case_id": "BFA-005", "engine": "postgresql",
                                "variant": "fixed" if fixed else "broken", "outcome": outcome,
                                "observed": observed,
                                "diagnostic": "UnexpectedMigrationWindow" if outcome == "test_failure" else None})
    return results


def payment(fixed: bool, connect: dict) -> dict:
    """Scoped business idempotency after a lost acknowledgement, not a live transfer."""
    with psycopg.connect(**connect, autocommit=True) as db:
        db.execute("DROP TABLE IF EXISTS bfa_ledger, bfa_requests")
        db.execute("CREATE TABLE bfa_ledger (scope text, amount int)")
        db.execute("CREATE TABLE bfa_requests (scope text, key text, amount int, PRIMARY KEY(scope, key))")

        def charge(scope, key, amount):
            with db.transaction():
                if fixed:
                    inserted = db.execute(
                        "INSERT INTO bfa_requests VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING amount",
                        (scope, key, amount),
                    ).fetchone()
                    if inserted is None:
                        saved, = db.execute(
                            "SELECT amount FROM bfa_requests WHERE scope=%s AND key=%s", (scope, key)
                        ).fetchone()
                        return "replayed" if saved == amount else "conflict"
                db.execute("INSERT INTO bfa_ledger VALUES (%s,%s)", (scope, amount))
                return "committed"

        charge("shop-a", "order-1", 1200)
        replay = charge("shop-a", "order-1", 1200)
        mismatch = charge("shop-a", "order-1", 1500)
        charge("shop-b", "order-1", 500)
        rows = dict(db.execute("SELECT scope, count(*) FROM bfa_ledger GROUP BY scope").fetchall())
    return {"first_scope_effects": rows["shop-a"], "other_scope_effects": rows["shop-b"],
            "replay": replay, "payload_mismatch": mismatch}


@contextmanager
def two_sessions(connect: dict):
    with psycopg.connect(**connect, autocommit=True) as first, psycopg.connect(
        **connect, autocommit=True,
    ) as second:
        yield first, second


def lost_update(fixed: bool, connect: dict) -> dict:
    """Two sessions; the explicit schedule guarantees both snapshots predate writes."""
    with two_sessions(connect) as (first, second):
        first.execute("DROP TABLE IF EXISTS bfa_counter")
        first.execute("CREATE TABLE bfa_counter (value int NOT NULL)")
        first.execute("INSERT INTO bfa_counter VALUES (100)")
        snapshots = [db.execute("SELECT value FROM bfa_counter").fetchone()[0] for db in (first, second)]
        accepted = 0
        for db, snapshot, delta in zip((first, second), snapshots, (7, 11), strict=True):
            write = db.execute(
                "UPDATE bfa_counter SET value=value+%s" if fixed else "UPDATE bfa_counter SET value=%s",
                (delta if fixed else snapshot + delta,),
            )
            accepted += write.rowcount
        final, = first.execute("SELECT value FROM bfa_counter").fetchone()
    return {"final": final, "expected": 118, "accepted_updates": accepted}


def inventory(fixed: bool, connect: dict) -> dict:
    with two_sessions(connect) as (first, second):
        first.execute("DROP TABLE IF EXISTS bfa_inventory, bfa_reservations")
        first.execute("CREATE TABLE bfa_inventory (available int NOT NULL)")
        first.execute("CREATE TABLE bfa_reservations (customer text PRIMARY KEY)")
        first.execute("INSERT INTO bfa_inventory VALUES (1)")
        snapshots = [db.execute("SELECT available FROM bfa_inventory").fetchone()[0] for db in (first, second)]
        for db, customer, snapshot in zip((first, second), ("a", "b"), snapshots, strict=True):
            with db.transaction():
                if fixed:
                    claimed = db.execute(
                        "UPDATE bfa_inventory SET available=available-1 WHERE available>0"
                    ).rowcount == 1
                else:
                    claimed = snapshot > 0
                    if claimed:
                        db.execute("UPDATE bfa_inventory SET available=%s", (snapshot - 1,))
                if claimed:
                    db.execute("INSERT INTO bfa_reservations VALUES (%s)", (customer,))
        stock, = first.execute("SELECT available FROM bfa_inventory").fetchone()
        reserved, = first.execute("SELECT count(*) FROM bfa_reservations").fetchone()
    return {"remaining": stock, "reserved": reserved, "initial": 1}


def deadlock(fixed: bool, connect: dict) -> dict:
    """Coordinate two PostgreSQL row-lock plans; never relies on wall-clock sleeps."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    with psycopg.connect(**connect, autocommit=True) as setup:
        setup.execute("DROP TABLE IF EXISTS bfa_deadlock")
        setup.execute("CREATE TABLE bfa_deadlock (id int PRIMARY KEY, changes int NOT NULL)")
        setup.execute("INSERT INTO bfa_deadlock VALUES (1,0), (2,0)")
    first_locks = Barrier(2, timeout=5)

    def execute(plan):
        with psycopg.connect(**connect, autocommit=True) as db:
            db.execute("SET deadlock_timeout = '100ms'")
            try:
                with db.transaction():
                    db.execute("UPDATE bfa_deadlock SET changes=changes+1 WHERE id=%s", (plan[0],))
                    if not fixed:
                        # The mutually exclusive first locks are both owned before either waits.
                        first_locks.wait()
                    db.execute("UPDATE bfa_deadlock SET changes=changes+1 WHERE id=%s", (plan[1],))
                return "ok"
            except psycopg.errors.DeadlockDetected as exc:
                return exc.sqlstate

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(execute, ((1, 2), (1, 2) if fixed else (2, 1))))
    with psycopg.connect(**connect, autocommit=True) as check_rows:
        effects, = check_rows.execute("SELECT sum(changes) FROM bfa_deadlock").fetchone()
    return {"cycle_observed": "40P01" in results, "deadlocks": results.count("40P01"),
            "operations_completed": results.count("ok"), "row_effects": effects}


def deadlock_invariant(observed: dict) -> bool:
    return LABS["BFA-006"][1](observed) and observed["deadlocks"] == 0 and observed["row_effects"] == 4


def pagination_cursor(fixed: bool, connect: dict) -> dict:
    """One fixed snapshot and two real PostgreSQL keyset queries."""
    with psycopg.connect(**connect, autocommit=True) as db:
        db.execute("CREATE TEMP TABLE bfa_page (created_tick int NOT NULL, id int PRIMARY KEY)")
        db.execute("INSERT INTO bfa_page VALUES (100,1), (100,2), (100,3), (101,4)")
        first = db.execute("SELECT created_tick,id FROM bfa_page ORDER BY created_tick,id LIMIT 2").fetchall()
        if fixed:
            second = db.execute(
                "SELECT created_tick,id FROM bfa_page WHERE (created_tick,id) > (%s,%s) "
                "ORDER BY created_tick,id LIMIT 2", first[-1],
            ).fetchall()
        else:
            second = db.execute(
                "SELECT created_tick,id FROM bfa_page WHERE created_tick > %s "
                "ORDER BY created_tick,id LIMIT 2", (first[-1][0],),
            ).fetchall()
        expected_count, = db.execute("SELECT count(*) FROM bfa_page").fetchone()
        return page_result(first, second, expected_count)


POSTGRES_CASES = {
    "BFA-018": (pagination_cursor, LABS["BFA-018"][1], {
        "rows_seen": 3, "unique_rows": 3, "expected_rows": 4, "sequence": "1,2,4",
    }),
    "BFA-001": (payment, LABS["BFA-001"][1], {
        "first_scope_effects": 3, "other_scope_effects": 1,
        "replay": "committed", "payload_mismatch": "committed",
    }),
    "BFA-002": (lost_update, LABS["BFA-002"][1], {
        "final": 111, "expected": 118, "accepted_updates": 2,
    }),
    "BFA-003": (inventory, LABS["BFA-003"][1], {
        "remaining": 0, "reserved": 2, "initial": 1,
    }),
    "BFA-005": (migration, check, {
        "foreground_sqlstate": "55P03", "foreground_write_served": False, "unbackfilled_rows": 0,
        "normalization_errors": 0, "total_rows": 3, "lock_budget_ms": LOCK_BUDGET_MS,
    }),
    "BFA-006": (deadlock, deadlock_invariant, {
        "cycle_observed": True, "deadlocks": 1, "operations_completed": 1, "row_effects": 2,
    }),
}


def proof(pg_bin: Path, case_id: str = "BFA-005") -> list[dict]:
    return verify(pg_bin, (case_id,))


def verify(pg_bin: Path, case_ids: tuple[str, ...]) -> list[dict]:
    with cluster(pg_bin) as connection:
        results = []
        for case_id in case_ids:
            workload, invariant, expected_broken = POSTGRES_CASES[case_id]
            for variant in ("broken", "fixed"):
                observed = workload(variant == "fixed", connection)
                outcome = "invariant_holds" if invariant(observed) else "invariant_violation"
                diagnostic = None
                if variant == "broken" and (
                    outcome != "invariant_violation" or observed != expected_broken
                ):
                    # A generic failure (or unintended violation) is not evidence.
                    outcome, diagnostic = "test_failure", "UnexpectedBrokenObservation"
                results.append({"schema_version": 1, "case_id": case_id, "engine": "postgresql",
                                "variant": variant, "outcome": outcome, "observed": observed,
                                "diagnostic": diagnostic})
    return results
