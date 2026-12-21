"""Query helpers for the standalone BFA-018 newest-first SQLite rehearsal."""

from sqlite3 import Connection


Cursor = tuple[int, int]
Row = tuple[int, int]

_SELECT = "SELECT created_at, id FROM feed"
_ORDER = "ORDER BY created_at DESC, id DESC LIMIT ?"


def fetch_page(db: Connection, cursor: Cursor | None, size: int) -> list[Row]:
    """Seek strictly below the entire last ordering key, not just its timestamp."""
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
    sql = f"{_SELECT} WHERE created_at < ? {_ORDER}"
    return db.execute(sql, (cursor[0], size)).fetchall()
