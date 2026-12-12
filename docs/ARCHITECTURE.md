# Architecture and proof boundaries

`cases/*/case.yaml` is the catalog source. Contracts describe measurements; the corresponding workload returns observations; its separate predicate is the sole normal route to an invariant verdict. `schemas/` validates catalog and evidence using JSON Schema Draft 2020-12. The installed CLI currently reads the catalog and schemas from a checkout; the package is not a standalone distributed viewer.

The site generator validates the same case index and runs both variants. It refuses to render a case unless broken violates and fixed holds. Paths are relative so the same files can be served at an origin root, a project subpath, or under a fork. The HTML catalog, guidance and evidence work without JavaScript. First-party progressive enhancements provide search and copying; the site does not require external APIs or tracking. Page assets are maintained in this repo. The component composition takes inspiration from 21st.dev but uses original layouts and styles.

Portable cases use local SQLite or an explicit in-process schedule. This avoids container startup for first use. Optional PostgreSQL fixtures use a disposable cluster and separate evidence; a SQLite verdict does not establish a PostgreSQL verdict. The PostgreSQL migration case records SQLSTATE and progress under a configured 100 ms lock budget and makes no general availability claim. See [PostgreSQL lock timeout](https://www.postgresql.org/docs/current/runtime-config-client.html#GUC-LOCK-TIMEOUT), [ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html) and [concurrent indexing](https://www.postgresql.org/docs/current/sql-createindex.html#SQL-CREATEINDEX-CONCURRENTLY).

The preview intentionally ships source and fixtures, not integrations with clients, tenants, or payment providers. Each reference recipe must distinguish local commit semantics from external delivery, and fixture assertions from production SLOs.

CI exercises the checked-in [uv lockfile](https://docs.astral.sh/uv/concepts/projects/sync/) on Linux, Windows, and macOS, plus a separate PostgreSQL job. Automated runner reproduction is not an independent reviewer trial. Pull requests run without deployment privileges; Pages deploys the tested static bundle from upstream main only. GitHub Actions dependencies use full commit SHAs. No production credentials are needed. See [GitHub secure use](https://docs.github.com/en/actions/reference/security/secure-use) and [Pages workflow configuration](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).

## One fixture, two behaviors, one verdict rule

```mermaid
flowchart LR
  A[Versioned case contract] --> W[Synthetic workload]
  W --> B[Broken implementation]
  W --> F[Fixed implementation]
  B --> P[Same invariant predicate]
  F --> P
  P --> E[Validated broken and fixed evidence JSON]
  E --> C[Static comparison and checksums]
  E --> T[Regression test]
```

The static comparator only displays the committed fixture's generated evidence. The “Show only changed fields” control compares JSON values without changing the experiment, applying fixes, or making a network request. The full table and both raw JSON downloads remain available without JavaScript. In the evidence table, absent is different from JSON null and false is different from zero.

`evidence-index.json` records the length, SHA-256 and identity of both output files per case. Use it to check that a downloaded JSON file matches the published evidence bundle. The index is an integrity aid, not a signature, provenance attestation or production claim. Optional provider tests run separately and do not silently change the evidence shown in the static portable preview.

[Idempotency](guides/IDEMPOTENCY.md) · [Distributed transaction boundaries](guides/DISTRIBUTED_TRANSACTIONS.md) · [Independent first run](FIRST-RUN-REVIEW.md)
