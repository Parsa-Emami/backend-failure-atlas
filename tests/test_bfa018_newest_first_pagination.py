"""Fixed-fixture SQLite rehearsal: newest-first pagination across page sizes.

Not a concurrent-writer or production guarantee. The published BFA-018 simulation
and PostgreSQL evidence are unchanged.
"""

import sqlite3
from contextlib import closing

import pytest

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


def _pages(fetch, size=PAGE_SIZE):
    pages, cursor = [], None
    with closing(_db()) as db:
        # Bound the walk so a helper that never advances fails instead of hanging.
        for _ in range(len(ROWS) + 1):
            page = fetch(db, cursor, size)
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


@pytest.mark.parametrize("fetch", [fetch_page, broken_fetch_page_timestamp_only])
@pytest.mark.parametrize("cursor", [None, (100, 3)])
@pytest.mark.parametrize(
    "size, error",
    [
        (-1, ValueError),
        (0, ValueError),
        (2**63, ValueError),
        (True, TypeError),
        (1.0, TypeError),
        ("2", TypeError),
    ],
)
def test_invalid_size_fails_before_sql(fetch, cursor, size, error):
    with closing(_db()) as db:
        queries = []
        db.set_trace_callback(queries.append)
        with pytest.raises(error, match="page size"):
            fetch(db, cursor, size)
        assert queries == []


@pytest.mark.parametrize("size", [1, 3, 4, 7, 2**63 - 1])
def test_page_size_changes_only_the_boundaries(size):
    expected = [4, 3, 2, 1, 6, 5]
    chunks = [expected[i:i + size] for i in range(0, len(expected), size)]
    assert _pages(fetch_page, size) == [*chunks, []]
