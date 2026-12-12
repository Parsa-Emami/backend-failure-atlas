# PostgreSQL companion fixtures

The default quickstart uses SQLite and in-process models. These **optional companion proofs** use a real PostgreSQL cluster. Install the PostgreSQL server binaries from your platform's distribution, and run under a non-root Unix account (Linux/macOS, or WSL). No external DSN is accepted.

```sh
uv sync --locked --group postgres
uv run --locked --group postgres bfa postgres-verify --pg-bin "$(pg_config --bindir)"
uv run --locked --group postgres bfa postgres-verify BFA-005 --pg-bin "$(pg_config --bindir)"
```

The command initializes a fresh temporary cluster, disables TCP (including loopback TCP), runs over a private Unix socket, then stops PostgreSQL and removes the temporary files. The example enables trust only on that private temporary socket; never apply those settings to a shared service. A missing binary, connection problem, or unexpected driver exception is not proof of the intended failure.

## Migration lock budget (BFA-005)

Both paths begin with an expanded schema and compatible writers. In the broken path the migration holds an **ACCESS EXCLUSIVE** lock while a foreground insert attempts to run; PostgreSQL reports **55P03** under the configured **100 ms** lock budget. In the fixed path the migration holds a row update open while the distinct foreground insert succeeds; then the remaining batches finish. Both variants observe SQLSTATE, row count and normalization completeness. The budget is a server setting, not a wall-clock benchmark.

The proof covers one deterministic foreground write and one expansion/backfill pattern. It does not cover every DDL lock, production data volume, online index build, or availability under arbitrary scheduling. See [PostgreSQL table locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-TABLES) and [lock_timeout](https://www.postgresql.org/docs/current/runtime-config-client.html#GUC-LOCK-TIMEOUT).


## Pagination cursor ties (BFA-018)

This pair runs two keyset queries over the same four immutable rows. Three rows share a timestamp. The first page is sorted by timestamp and a unique ID; the broken second query seeks only by timestamp and misses ID 3. The fixed query seeks with a row comparison against the complete ordering key. The portable and real PostgreSQL cases share the same exact-sequence invariant. No concurrent writes, replication behavior, or index performance claim is made.

## Boundaries

The companion checks cover duplicate committed effects, lost updates, overselling, migration locks, circular waits, and timestamp-tied keyset pagination. The remaining cases use deliberately simpler engines; they make no PostgreSQL, network broker, or production-latency claim. PostgreSQL error states such as `55P03` and `40P01` are specific observations; unrelated setup, connection, and statement errors are not evidence for those cases.
