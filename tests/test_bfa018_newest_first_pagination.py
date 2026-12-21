"""Fixed-fixture SQLite rehearsal: newest-first pagination across three pages.

Not a concurrent-writer or production guarantee. The published BFA-018 simulation
and PostgreSQL evidence are unchanged.
"""

import sqlite3
from contextlib import closing

from backend_failure_atlas.sqlite_pagination import (
    broken_fetch_page_timestamp_only,
    fetch_page,
)

ROWS = [(100, 1), (100, 2), (100, 3), (101, 4), (99, 5), (99, 6)]
PAGE_SIZE = 2


def _db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE feed (created_at INTEGER, id INTEGER)")
    db.executemany("INSERT INTO feed VALUES (?, ?)", ROWS)
    return db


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
    pages = _pages(broken_fetch_page_timestamp_only)
    assert pages == [[4, 3], [6, 5], []]  # ids 2 and 1 are skipped
    assert [i for page in pages for i in page] == [4, 3, 6, 5]


def test_composite_cursor_visits_every_row_once_and_terminates():
    pages = _pages(fetch_page)
    assert pages == [[4, 3], [2, 1], [6, 5], []]
    visited = [i for page in pages for i in page]
    assert len(visited) == len(set(visited)) == len(ROWS)
