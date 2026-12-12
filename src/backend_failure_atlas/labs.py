"""Deterministic, isolated workloads. A case returns facts, never a verdict."""
from __future__ import annotations

from contextlib import closing
from heapq import heappop, heappush
from random import Random
import sqlite3

from .cache_model import cache_freshness_holds, stale_cache_invalidation
from .expanded_labs import ADDITIONAL_LABS
from .reliability import connection_pool, message_delivery, ordered_locks, outbox


def payment(fixed: bool) -> dict:
    """One database, simulated client retry after a lost response."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE ledger (scope TEXT, amount INT);
            CREATE TABLE requests (
                scope TEXT, key TEXT, amount INT,
                PRIMARY KEY(scope, key));
        """)

        def charge(scope: str, key: str, amount: int) -> str:
            with db:
                if fixed:
                    reservation = db.execute(
                        "INSERT INTO requests VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                        (scope, key, amount),
                    )
                    if reservation.rowcount == 0:
                        saved, = db.execute(
                            "SELECT amount FROM requests WHERE scope=? AND key=?",
                            (scope, key),
                        ).fetchone()
                        return "replayed" if saved == amount else "conflict"
                db.execute("INSERT INTO ledger VALUES (?, ?)", (scope, amount))
                return "committed"

        charge("shop-a", "order-1", 1200)
        replay = charge("shop-a", "order-1", 1200)
        mismatch = charge("shop-a", "order-1", 1500)
        charge("shop-b", "order-1", 500)
        rows = dict(db.execute("SELECT scope, count(*) FROM ledger GROUP BY scope"))
    return {"first_scope_effects": rows["shop-a"], "other_scope_effects": rows["shop-b"],
            "replay": replay, "payload_mismatch": mismatch}


def lost_update(fixed: bool) -> dict:
    """Explicit read/read/write/write schedule; no reliance on thread timing."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("CREATE TABLE counter(value INTEGER); INSERT INTO counter VALUES(100);")
        first, = db.execute("SELECT value FROM counter").fetchone()
        second, = db.execute("SELECT value FROM counter").fetchone()
        for snapshot, delta in ((first, 7), (second, 11)):
            with db:
                if fixed:
                    db.execute("UPDATE counter SET value=value+?", (delta,))
                else:
                    db.execute("UPDATE counter SET value=?", (snapshot + delta,))
        final, = db.execute("SELECT value FROM counter").fetchone()
    return {"final": final, "expected": 118, "accepted_updates": 2}


def inventory(fixed: bool) -> dict:
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE inventory (available INTEGER);
            INSERT INTO inventory VALUES (1);
            CREATE TABLE reservations (customer TEXT PRIMARY KEY);
        """)
        snapshots = [db.execute("SELECT available FROM inventory").fetchone()[0] for _ in range(2)]
        for customer, snapshot in zip(("a", "b"), snapshots, strict=True):
            with db:
                if fixed:
                    claimed = db.execute(
                        "UPDATE inventory SET available=available-1 WHERE available>0"
                    ).rowcount == 1
                else:
                    claimed = snapshot > 0
                    if claimed:
                        db.execute("UPDATE inventory SET available=?", (snapshot - 1,))
                if claimed:
                    db.execute("INSERT INTO reservations VALUES (?)", (customer,))
        stock, = db.execute("SELECT available FROM inventory").fetchone()
        reserved, = db.execute("SELECT count(*) FROM reservations").fetchone()
    return {"remaining": stock, "reserved": reserved, "initial": 1}


def retry_storm(fixed: bool) -> dict:
    """Virtual milliseconds; stable event order and seeded, injected jitter."""
    rng = Random(419)
    queue = [(0, client, 1) for client in range(13)]
    remaining_retries = 6
    deadline_ms = 40
    attempts: dict[int, int] = {}
    permanent_retries = 0
    while queue:
        now, client, attempt = heappop(queue)
        attempts[now] = attempts.get(now, 0) + 1
        permanent = client == 12
        if permanent and attempt > 1:
            permanent_retries += 1
        if attempt == 4:
            continue
        if fixed:
            retry_at = now + 12 * 2 ** (attempt - 1) + rng.randrange(8)
            if permanent or remaining_retries == 0 or retry_at >= deadline_ms:
                continue
            remaining_retries -= 1
        else:
            retry_at = now + 20
        heappush(queue, (retry_at, client, attempt + 1))
    return {"initial_attempts": attempts[0], "retry_attempts": sum(attempts.values()) - attempts[0],
            "peak_retries_per_tick": max(n for t, n in attempts.items() if t > 0),
            "last_attempt_ms": max(attempts), "permanent_retries": permanent_retries}


def migration(fixed: bool) -> dict:
    """Real SQLite writer lock, explicit holder, zero wait, and bounded batches.

    The workload schedules a foreground write while a migration owns the
    writer lock. No clocks, sleeps, external endpoints or user database.
    """
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / "lab.db"
        with closing(sqlite3.connect(path, timeout=0)) as ddl, closing(
            sqlite3.connect(path, timeout=0)
        ) as live:
            ddl.executescript("""
                CREATE TABLE events (id INTEGER PRIMARY KEY, value TEXT NOT NULL);
                INSERT INTO events(value) VALUES ('one'), ('two'), ('three');
            """)
            ddl.execute("ALTER TABLE events ADD COLUMN normalized TEXT")
            if not fixed:
                ddl.execute("BEGIN IMMEDIATE")
                ddl.execute("UPDATE events SET normalized=upper(value)")
            else:
                with ddl:
                    ddl.execute("UPDATE events SET normalized=upper(value) WHERE id=1")
            try:
                with live:
                    live.execute("INSERT INTO events(value, normalized) VALUES ('four', 'FOUR')")
                served = True
            except sqlite3.OperationalError as exc:
                if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                    raise
                served = False
            ddl.commit()
            if fixed:
                for row_id in (2, 3):
                    with ddl:
                        ddl.execute("UPDATE events SET normalized=upper(value) WHERE id=?", (row_id,))
            missing, = ddl.execute("SELECT count(*) FROM events WHERE normalized IS NULL").fetchone()
    return {"foreground_write_served": served, "unbackfilled_rows": missing, "lock_budget_ms": 0}


ENGINE = {"BFA-001": "sqlite", "BFA-002": "sqlite", "BFA-003": "sqlite",
          "BFA-004": "simulation", "BFA-005": "sqlite", "BFA-006": "simulation",
          "BFA-007": "sqlite", "BFA-008": "sqlite", "BFA-009": "simulation", "BFA-010": "simulation"}

POSTGRES_COMPANIONS = frozenset({"BFA-001", "BFA-002", "BFA-003", "BFA-005", "BFA-006", "BFA-018"})

# The same invariant predicates run against both variants.
LABS = {
    "BFA-001": (payment, lambda o: o["first_scope_effects"] == o["other_scope_effects"] == 1
                and o["replay"] == "replayed" and o["payload_mismatch"] == "conflict"),
    "BFA-002": (lost_update, lambda o: o["final"] == o["expected"] and o["accepted_updates"] == 2),
    "BFA-003": (inventory, lambda o: o["reserved"] == 1 and o["remaining"] >= 0
                and o["remaining"] + o["reserved"] == o["initial"]),
    "BFA-004": (retry_storm, lambda o: o["initial_attempts"] == 13
                and 0 < o["retry_attempts"] <= 6 and o["peak_retries_per_tick"] <= 3
                and o["last_attempt_ms"] < 40 and o["permanent_retries"] == 0),
    "BFA-005": (migration, lambda o: o["foreground_write_served"] and o["unbackfilled_rows"] == 0),
    "BFA-006": (ordered_locks, lambda o: not o["cycle_observed"] and o["operations_completed"] == 2),
    "BFA-007": (message_delivery, lambda o: o["deliveries"] == 3
                and o["first_message_effects"] == o["second_message_effects"] == 1),
    "BFA-008": (outbox, lambda o: o["orders_committed"] == o["delivered_events"] == 1
                and o["pending_events"] == 0 and o["recovery_passes"] == 2),
    "BFA-009": (connection_pool, lambda o: o["offered"] == o["started"] + o["rejected"] == 8
                and o["started"] >= 2 and o["max_queue_wait_ms"] < o["admission_deadline_ms"]),
    "BFA-010": (stale_cache_invalidation, cache_freshness_holds),
}

ENGINE.update(dict.fromkeys(ADDITIONAL_LABS, "simulation"))
LABS.update(ADDITIONAL_LABS)
