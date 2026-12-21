# Newest-first cursor ties (SQLite companion)

This standalone in-memory rehearsal complements the ascending BFA-018 portable
model and PostgreSQL companion without changing either one's evidence.

Run from the repository root:

```sh
uv run --locked pytest -q tests/test_bfa018_newest_first_pagination.py
```

The fixture sorts by `created_at DESC, id DESC`, with `id` unique, and takes
two rows per page. Both variants start with IDs `[4, 3]`. At that boundary
the last key is `(100, 3)`. Seeking only with `created_at < 100` skips both
unseen rows at time `100` (IDs `2` and `1`), so the next page is `[6, 5]`.

The composite cursor stores the last row's **timestamp and ID**. The next page
uses `created_at < ? OR (created_at = ? AND id < ?)` with the last timestamp
bound twice and the last ID bound once. This uses the same ordering as the
first page and includes lower IDs at the same timestamp without revisiting the
boundary row. The regression checks `[4, 3]`, `[2, 1]`, `[6, 5]`, then an
empty page, plus uniqueness. Cursor values and the page size are bound
parameters, not interpolated SQL.

This proves the seek logic for a fixed fixture only. It does not define
what a client should see while rows are inserted or re-ordered, and it does
not measure production performance. A live feed still needs an explicit
policy for concurrent changes.
