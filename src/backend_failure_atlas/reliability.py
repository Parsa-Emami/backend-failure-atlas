"""Deterministic, offline reliability models and SQLite teaching fixtures."""
from __future__ import annotations

from contextlib import closing
from heapq import heapreplace
import sqlite3


def ordered_locks(fixed: bool) -> dict:
    """Trace two lock plans through a tiny, synchronous wait-for graph."""
    plans = ((1, 2), (1, 2) if fixed else (2, 1))
    offset = [0, 0]
    held: dict[int, int] = {}
    blocked: dict[int, int] = {}
    completed: set[int] = set()

    while len(completed) < len(plans):
        progressed = False
        blocked.clear()
        for actor, plan in enumerate(plans):
            if actor in completed:
                continue
            lock = plan[offset[actor]]
            if lock in held and held[lock] != actor:
                blocked[actor] = held[lock]
                continue
            held[lock] = actor
            offset[actor] += 1
            progressed = True
            if offset[actor] == len(plan):
                completed.add(actor)
                for resource in plan:
                    del held[resource]
        if not progressed:
            cycle = blocked == {0: 1, 1: 0}
            return {"cycle_observed": cycle, "operations_completed": len(completed)}
    return {"cycle_observed": False, "operations_completed": len(completed)}


def message_delivery(fixed: bool) -> dict:
    """A local delivery schedule: first acknowledgement goes missing after commit."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE deliveries(message_id TEXT PRIMARY KEY);
            CREATE TABLE notifications(message_id TEXT NOT NULL);
        """)
        for message_id in ("notice-1", "notice-1", "notice-2"):
            with db:
                if fixed and db.execute(
                    "INSERT INTO deliveries VALUES (?) ON CONFLICT DO NOTHING", (message_id,)
                ).rowcount == 0:
                    continue
                db.execute("INSERT INTO notifications VALUES (?)", (message_id,))
        grouped = dict(db.execute(
            "SELECT message_id, count(*) FROM notifications GROUP BY message_id"
        ))
    return {"deliveries": 3, "first_message_effects": grouped["notice-1"],
            "second_message_effects": grouped["notice-2"]}


def outbox(fixed: bool) -> dict:
    """Check preserved intent when a process disappears just after a DB commit."""
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / "outbox.db"
        with closing(sqlite3.connect(path)) as producer:
            producer.executescript("""
                CREATE TABLE orders(id TEXT PRIMARY KEY);
                CREATE TABLE outbox(event_id TEXT PRIMARY KEY, order_id TEXT NOT NULL, delivered INT NOT NULL);
            """)
            with producer:
                producer.execute("INSERT INTO orders VALUES ('example-order')")
                if fixed:
                    producer.execute("INSERT INTO outbox VALUES ('event-1', 'example-order', 0)")
            # The producer stops after commit, before it could publish anything.
        # A replacement process has only the durable database; local receiver is a model.
        sent: list[str] = []
        with closing(sqlite3.connect(path)) as relay:
            committed_count, = relay.execute("SELECT count(*) FROM orders").fetchone()
            for _ in range(2):
                for (event_id,) in relay.execute("SELECT event_id FROM outbox WHERE delivered=0").fetchall():
                    sent.append(event_id)
                    with relay:
                        relay.execute("UPDATE outbox SET delivered=1 WHERE event_id=?", (event_id,))
            pending, = relay.execute("SELECT count(*) FROM outbox WHERE delivered=0").fetchone()
    return {"orders_committed": committed_count, "delivered_events": len(sent),
            "pending_events": pending, "recovery_passes": 2}


def connection_pool(fixed: bool) -> dict:
    """A virtual-time pool with deterministic simultaneous arrivals; no sockets."""
    workers = [0, 0]  # Two connections; heap stores their next available tick.
    started = rejected = max_wait = 0
    for _ in range(8):
        next_slot = workers[0]
        if fixed and next_slot >= 5:
            rejected += 1
            continue
        heapreplace(workers, next_slot + 4)
        started += 1
        max_wait = max(max_wait, next_slot)
    return {"offered": 8, "started": started, "rejected": rejected,
            "max_queue_wait_ms": max_wait, "admission_deadline_ms": 5}
