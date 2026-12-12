"""Small deterministic schedules for the second Atlas collection.

The same workload feeds both variants. No wall-clock sleeps, external
requests, production credentials, or running services are involved.
"""
from __future__ import annotations

from collections import deque


def stampede(fixed: bool) -> dict:
    # All reads observe the same miss before the origin supplies revision 7.
    readers = range(6)
    outstanding = []
    for reader in readers:
        if not fixed or not outstanding:
            outstanding.append(reader)
    answers = {reader: 7 for reader in readers} if outstanding else {}
    return {"origin_loads": len(outstanding), "served": len(answers),
            "correct": sum(rev == 7 for rev in answers.values())}


def ttl_gap(fixed: bool) -> dict:
    # Virtual Redis expiration. Both paths crash after the first command.
    store = {}
    now, ttl = 0, 5
    store["session"] = ("draft", now + ttl if fixed else None)
    now = 6
    stale_keys = [key for key, (_, expiry) in store.items() if expiry is not None and expiry <= now]
    for key in stale_keys:
        del store[key]
    return {"writes": 1, "crash_after_first_command": True, "remaining": len(store)}


def lease_ownership(fixed: bool) -> dict:
    # A expires, B acquires and then A sends a delayed release.
    lease = "a"
    lease = None
    if lease is None:
        lease = "b"
    if not fixed or lease == "a":
        lease = None
    second_holder_preserved = lease == "b"
    if lease is None:
        lease = "c"
    return {"second_holder_preserved": second_holder_preserved, "third_acquired": lease == "c"}


def early_ack(fixed: bool) -> dict:
    unacked = {"job-1"}
    effects = set()
    # Crash after delivery and before the commit, then reconnect.
    if not fixed:
        unacked.remove("job-1")
    redelivered = len(unacked)
    for message in tuple(unacked):
        effects.add(message)
        unacked.remove(message)
    return {"effects": len(effects), "redeliveries": redelivered, "pending": len(unacked)}


def poison_requeue(fixed: bool) -> dict:
    pending = deque(("bad", "good"))
    dead, processed, rejected = [], [], 0
    # Two total delivery slots in a virtual worker.
    for _ in range(2):
        message = pending.popleft()
        if message == "bad":
            rejected += 1
            if fixed:
                dead.append(message)
            else:
                pending.appendleft(message)
        else:
            processed.append(message)
    return {"processed_good": len(processed), "dead_letters": len(dead),
            "rejections": rejected, "backlog": len(pending)}


def out_of_order(fixed: bool) -> dict:
    applied = 0
    revision = 0
    # Absolute state snapshots, not incremental deltas.
    status = "pending"
    for candidate, next_status in ((2, "shipped"), (1, "packed")):
        if not fixed or candidate > revision:
            revision, status = candidate, next_status
            applied += 1
    return {"revision": revision, "status": status, "applied": applied}


def replica_freshness(fixed: bool) -> dict:
    primary, replica, commit_token = 2, 1, 2
    # No waiting for a replica; selectively fall back for causal reads.
    reader_revision = primary if fixed and replica < commit_token else replica
    other_reader_revision = replica
    return {"writer_reads": reader_revision, "other_reader_reads": other_reader_revision,
            "commit_token": commit_token}


def page_result(first, second, expected_count: int) -> dict:
    ids = [row_id for _, row_id in first + second]
    return {"rows_seen": len(ids), "unique_rows": len(set(ids)), "expected_rows": expected_count,
            "sequence": ",".join(map(str, ids))}


def cursor_tie(fixed: bool) -> dict:
    rows = [(100, 1), (100, 2), (100, 3), (101, 4)]
    first = rows[:2]
    boundary = first[-1]
    remaining = [row for row in rows if (row > boundary if fixed else row[0] > boundary[0])]
    return page_result(first, remaining[:2], len(rows))


def saga_compensation(fixed: bool) -> dict:
    available = 2
    recorded = set()
    order_accepted = False
    # A reservation succeeds; payment then fails. Recovery polls twice.
    available -= 1
    reservation = ("order-7", "release")
    compensations = 0
    for _ in range(2):
        if fixed and reservation not in recorded:
            available += 1
            compensations += 1
            recorded.add(reservation)
    return {"available": available, "order_accepted": order_accepted, "compensations": compensations}


def checkpoint_recovery(fixed: bool) -> dict:
    source = {1: "a", 2: "b", 3: "c"}
    checkpoint = 1
    emitted = [source[checkpoint]]  # already committed before the crash
    for offset in sorted(source):
        if offset > checkpoint + (0 if fixed else 1):
            emitted.append(source[offset])
    return {"committed": len(emitted), "unique": len(set(emitted)), "sequence": "".join(emitted)}


ADDITIONAL_LABS = {
    "BFA-011": (stampede, lambda o: o["origin_loads"] == 1 and o["served"] == o["correct"] == 6),
    "BFA-012": (ttl_gap, lambda o: o["writes"] == 1 and o["crash_after_first_command"] and o["remaining"] == 0),
    "BFA-013": (lease_ownership, lambda o: o["second_holder_preserved"] and not o["third_acquired"]),
    "BFA-014": (early_ack, lambda o: o["effects"] == o["redeliveries"] == 1 and o["pending"] == 0),
    "BFA-015": (poison_requeue, lambda o: o["processed_good"] == o["dead_letters"] == o["rejections"] == 1
                and o["backlog"] == 0),
    "BFA-016": (out_of_order, lambda o: o["revision"] == 2 and o["status"] == "shipped" and o["applied"] == 1),
    "BFA-017": (replica_freshness, lambda o: o["writer_reads"] >= o["commit_token"] == 2
                and o["other_reader_reads"] == 1),
    "BFA-018": (cursor_tie, lambda o: o["rows_seen"] == o["unique_rows"] == o["expected_rows"] == 4
                and o["sequence"] == "1,2,3,4"),
    "BFA-019": (saga_compensation, lambda o: o["available"] == 2 and o["compensations"] == 1
                and not o["order_accepted"]),
    "BFA-020": (checkpoint_recovery, lambda o: o["committed"] == o["unique"] == 3 and o["sequence"] == "abc"),
}
