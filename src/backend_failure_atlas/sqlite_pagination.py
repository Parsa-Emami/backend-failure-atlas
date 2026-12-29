"""Query helpers for the standalone BFA-018 newest-first SQLite rehearsal."""

from sqlite3 import Connection


Cursor = tuple[int, int]
Row = tuple[int, int]

_SELECT = "SELECT created_at, id FROM feed"
_ORDER = "ORDER BY created_at DESC, id DESC LIMIT ?"


def _validate_page_size(size: int) -> None:
    # SQLite treats a negative LIMIT as unbounded and zero as an empty page.
    if isinstance(size, bool) or not isinstance(size, int):
        raise TypeError("page size must be an integer")
    if not 1 <= size <= 2**63 - 1:
        raise ValueError("page size must be a positive signed 64-bit integer")


def fetch_page(db: Connection, cursor: Cursor | None, size: int) -> list[Row]:
    """Seek strictly below the entire last ordering key, not just its timestamp."""
    _validate_page_size(size)
    if cursor is None:
        return db.execute(f"{_SELECT} {_ORDER}", (size,)).fetchall()
    created_at, last_id = cursor
    sql = f"{_SELECT} WHERE created_at < ? OR (created_at = ? AND id < ?) {_ORDER}"
    return db.execute(sql, (created_at, created_at, last_id, size)).fetchall()


def broken_fetch_page_timestamp_only(
    db: Connection, cursor: Cursor | None, size: int
) -> list[Row]:
    """Known-broken comparison: rows tied with the cursor timestamp are lost."""
    if cursor is None:
        return fetch_page(db, None, size)
    _validate_page_size(size)
    sql = f"{_SELECT} WHERE created_at < ? {_ORDER}"
    return db.execute(sql, (cursor[0], size)).fetchall()
