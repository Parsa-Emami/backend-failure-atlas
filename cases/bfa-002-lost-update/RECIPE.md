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

In the `BFA-002` SQLite fixture, both approaches preserve `118`, but they solve slightly different problems:

- **Relative update** (`UPDATE ... SET value = value + delta`, per [SQLite `UPDATE`](https://www.sqlite.org/lang_update.html)): evaluates `value + delta` against the row's committed value inside the write statement, so blind concurrent increments compose without client retries. It only fits operations that can be expressed purely relative to the current column state.
- **Compare-and-swap** (`UPDATE ... SET value = new_value WHERE value = expected` or `WHERE version = expected`): detects stale snapshots instead of composing them, rejecting or forcing a retry on the second writer when another update landed first. It generalizes to arbitrary state transitions where the next state depends on business rules checked after the read.
