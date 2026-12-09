# PostgreSQL companion: BFA-005

The default quickstart uses SQLite; this **separate optional proof** runs a real PostgreSQL cluster. Install the PostgreSQL server binaries from your platform's distribution, and run under a non-root Unix account (Linux/macOS, or WSL). No external DSN is accepted.

```sh
uv sync --locked --group postgres
uv run --locked --group postgres bfa postgres-migration --pg-bin "$(pg_config --bindir)"
```

The command initializes a fresh temporary cluster, disables TCP (including loopback TCP), runs over a private Unix socket, then stops PostgreSQL and removes the temporary files. The example enables trust only on that private temporary socket; never apply those settings to a shared service. A missing binary, connection problem, or unexpected driver exception is not proof of the intended failure.

Both paths begin with an expanded schema and compatible writers. In the broken path the migration holds an **ACCESS EXCLUSIVE** lock while a foreground insert attempts to run; PostgreSQL reports **55P03** under the configured **100 ms** lock budget. In the fixed path the migration holds a row update open while the distinct foreground insert succeeds; then the remaining batches finish. Both variants observe SQLSTATE, row count and normalization completeness. The budget is a server setting, not a wall-clock benchmark.

The proof covers one deterministic foreground write and one expansion/backfill pattern. It does not cover every DDL lock, production data volume, online index build, or availability under arbitrary scheduling. See [PostgreSQL table locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-TABLES) and [lock_timeout](https://www.postgresql.org/docs/current/runtime-config-client.html#GUC-LOCK-TIMEOUT).
