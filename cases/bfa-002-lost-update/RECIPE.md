# BFA-002: Lost Update Regression Recipe

## Broken vs. Fixed Evidence

From a clean checkout:

```sh
uv sync --locked
uv run --locked bfa run BFA-002 broken   # exits 10: observed.final = 111 (expected 118)
uv run --locked bfa run BFA-002 fixed    # exits 0:  observed.final = 118 (expected 118)
```

## Language-Neutral Regression Recipe

Arrange a single counter row starting at `100`, force a `read / read / write / write` interleaving for two accepted increments (`+7` and `+11`), and assert that both increments survive:

```text
arrange:
  store.set("counter", 100)

act (interleaved):
  a_seen = tx_a.read("counter")        // 100
  b_seen = tx_b.read("counter")        // 100
  tx_a.apply_increment(delta = +7)     // must not overwrite later state blindly
  tx_b.apply_increment(delta = +11)    // must not clobber tx_a's +7

assert:
  store.get("counter") == 118
```

## Relative Update vs. Compare-and-Swap

The BFA-002 SQLite fixture demonstrates a relative `UPDATE`. Compare-and-swap is an alternative: detect a stale snapshot, then either reject the stale attempt or re-read and retry according to the operation's rules.

- **Relative update** (`UPDATE ... SET value = value + delta`, per [SQLite `UPDATE`](https://www.sqlite.org/lang_update.html)): evaluates `value + delta` against the row's committed value inside the write statement, so blind concurrent increments compose without client retries. It only fits operations that can be expressed purely relative to the current column state.
- **Compare-and-swap** (`UPDATE ... SET value = new_value WHERE value = expected` or `WHERE version = expected`): a stale write affects zero rows instead of overwriting the prior update, so preserving both accepted increments requires re-reading the updated state and retrying the second delta. It generalizes to arbitrary state transitions where the next state depends on business rules checked after the read.

Run the executable example: `uv run --locked pytest tests/test_bfa002_compare_and_swap.py` (disposable SQLite fixture; stale +11 changes 0 rows and the balance stays 107, then a retry reaches 118).
