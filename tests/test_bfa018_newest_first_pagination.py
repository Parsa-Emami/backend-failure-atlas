"""Fixed-fixture SQLite rehearsal: newest-first pagination across three pages.

Not a concurrent-writer or production guarantee. The published BFA-018 simulation
and PostgreSQL evidence are unchanged.

NOTE: `fetch_page` and `fetch_page_timestamp_only` are placeholders for the query
helper owned by the other half of the pairing; swap them for the real helper once
it lands. The fixture and assertions below are independent of their bodies.
"""

import sqlite3
from contextlib import closing

ROWS = [(100, 1), (100, 2), (100, 3), (101, 4), (99, 5), (99, 6)]
PAGE_SIZE = 2
SELECT = "SELECT created_at, id FROM feed"
ORDER = "ORDER BY created_at DESC, id DESC LIMIT ?"


def _db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE feed (created_at INTEGER, id INTEGER)")
    db.executemany("INSERT INTO feed VALUES (?, ?)", ROWS)
    return db


def fetch_page_timestamp_only(db, cursor, size):
    if cursor is None:
        return db.execute(f"{SELECT} {ORDER}", (size,)).fetchall()
    return db.execute(f"{SELECT} WHERE created_at < ? {ORDER}", (cursor[0], size)).fetchall()


def fetch_page(db, cursor, size):
    if cursor is None:
        return db.execute(f"{SELECT} {ORDER}", (size,)).fetchall()
    created_at, last_id = cursor
    sql = f"{SELECT} WHERE created_at < ? OR (created_at = ? AND id < ?) {ORDER}"
    return db.execute(sql, (created_at, created_at, last_id, size)).fetchall()


def _pages(fetch):
    pages, cursor = [], None
    with closing(_db()) as db:
        # Bound the walk so a helper that never advances fails instead of hanging.
        for _ in range(len(ROWS) + 1):
            page = fetch(db, cursor, PAGE_SIZE)
            pages.append([row_id for _, row_id in page])
            if not page:
                return pages
            cursor = page[-1]
    raise AssertionError(f"pagination did not terminate: {pages}")


def test_timestamp_only_cursor_skips_tied_rows():
    pages = _pages(fetch_page_timestamp_only)
    assert pages == [[4, 3], [6, 5], []]  # ids 2 and 1 are skipped
    assert [i for page in pages for i in page] == [4, 3, 6, 5]


def test_composite_cursor_visits_every_row_once_and_terminates():
    pages = _pages(fetch_page)
    assert pages == [[4, 3], [2, 1], [6, 5], []]
    visited = [i for page in pages for i in page]
    assert len(visited) == len(set(visited)) == len(ROWS)
