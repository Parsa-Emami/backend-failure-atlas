"""Executable compare-and-swap example for BFA-002 (disposable SQLite fixture).

Not part of the lab: the published broken (111) and fixed (118) runs are unchanged.
"""

import sqlite3

CAS = "UPDATE counter SET value = ?, version = version + 1 WHERE id = 1 AND version = ?"


def _read(db):
    return db.execute("SELECT value, version FROM counter WHERE id = 1").fetchone()


def test_compare_and_swap_rejects_stale_write_then_retry_keeps_both_increments():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE counter (id INTEGER PRIMARY KEY, value INTEGER, version INTEGER)")
    db.execute("INSERT INTO counter VALUES (1, 100, 0)")

    # Two snapshots before either increment is applied.
    a_value, a_version = _read(db)
    b_value, b_version = _read(db)

    # +7 succeeds against its fresh snapshot.
    assert db.execute(CAS, (a_value + 7, a_version)).rowcount == 1
    assert _read(db)[0] == 107

    # +11 with the stale snapshot changes zero rows; balance stays 107.
    assert db.execute(CAS, (b_value + 11, b_version)).rowcount == 0
    assert _read(db)[0] == 107

    # Re-read and reapply +11 once: exactly one row changes, final is 118.
    value, version = _read(db)
    assert db.execute(CAS, (value + 11, version)).rowcount == 1
    assert _read(db)[0] == 118
