# Backend Failure Atlas

**Small, executable reliability labs that prove a backend fix with the same assertion that catches the failure.**

[Try duplicate payments in your browser](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-001-duplicate-payment/index.html) · [Browse all labs](https://parsa-emami.github.io/backend-failure-atlas/) · [Run locally](#verify-the-first-failure)

**Status: public development preview, not a stable or tagged release.** The browser shows pre-generated evidence; run the lab locally for a fresh result. [Release gates](docs/ROADMAP.md) · [Independent first-run review](docs/FIRST-RUN-REVIEW.md) · [Format local results](docs/FIRST-RUN-REVIEW.md#optional-local-formatter)

[![Backend Failure Atlas duplicate-payment case: 3 ledger entries broken, 1 fixed](docs/images/duplicate-payment-preview.webp)](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-001-duplicate-payment/index.html)

*Screenshot of the public SQLite preview, not an installed lab result.*

## What it shows

A payment response is lost and the client retries. The broken model records **three** effects for one scoped key; the fixed model records **one**, replays the original intent, rejects changed payloads and permits independent keys across tenants. Both variants must pass through the same predicate so the comparison tests a behavior rather than a code path.

- Twenty runnable cases with deterministic schedules and paired broken/fixed evidence.
- Versioned case and evidence schemas; export JSON observations for review or regression checks.
- A static case catalog that works without JavaScript. Optional PostgreSQL companions prove selected database behaviors separately.

## Verify the first failure

**Prerequisites:** Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), and Python 3.11+; CI checks Python 3.11 and 3.12 and pins uv 0.13.13. The first setup downloads locked dependencies. No Docker, secrets, payment provider or live traffic is needed for the default labs.

Clone and install:

```sh
git clone https://github.com/Parsa-Emami/backend-failure-atlas.git
cd backend-failure-atlas
uv sync --locked
```

Run these commands **separately**; a successful reproduction of the broken variant exits nonzero on purpose:

```sh
uv run --locked bfa run BFA-001 broken
uv run --locked bfa run BFA-001 fixed
uv run --locked bfa verify
```

| Variant | Exit | JSON outcome | `observed.first_scope_effects` |
| --- | ---: | --- | ---: |
| Broken | 10 | `invariant_violation` | 3 |
| Fixed | 0 | `invariant_holds` | 1 |

Exit **20** means a dependency or environment problem; **30** means an unexpected test or contract problem. Neither is a reproduced failure. Check the exit immediately with `echo $LASTEXITCODE` in PowerShell or `echo $?` in Bash/zsh. Do not chain broken and fixed with `&&`.

Export a fresh record: `uv run --locked bfa run BFA-001 fixed --evidence result.json`. Compare with the [published broken JSON](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-001-duplicate-payment/broken.json) and [fixed JSON](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-001-duplicate-payment/fixed.json). Here JSON and the CLI are public interfaces; there is no hosted API.

See [development wheel installation and release checks](docs/RELEASE-REHEARSAL.md) to verify the installed CLI outside a checkout.

## Cases

| Case | What changes from broken to fixed |
| --- | --- |
| [BFA-001 Duplicate payment](cases/bfa-001-duplicate-payment/case.yaml) | Effects for one scoped key: **3 → 1** |
| [BFA-002 Lost update](cases/bfa-002-lost-update/case.yaml) | Counter after two accepted increments: **111 → 118** |
| [BFA-003 Inventory overselling](cases/bfa-003-inventory-overselling/case.yaml) | Reservations for one item: **2 → 1** |
| [BFA-004 Retry storm](cases/bfa-004-retry-storm/case.yaml) | Extra attempts under the same synthetic workload: **39 → 6** |
| [BFA-005 Unsafe database migration](cases/bfa-005-unsafe-migration/case.yaml) | Foreground SQLite write under the scheduled lock budget: **blocked → served** |
| [BFA-006 Database deadlock](cases/bfa-006-database-deadlock/case.yaml) | Competing intents: **circular wait → consistent lock order** |
| [BFA-007 Duplicate message delivery](cases/bfa-007-duplicate-message-delivery/case.yaml) | One logical message no longer repeats its committed effect |
| [BFA-008 Transactional outbox](cases/bfa-008-transactional-outbox/case.yaml) | A crash between operations no longer loses durable publish intent |
| [BFA-009 Connection pool exhaustion](cases/bfa-009-connection-pool-exhaustion/case.yaml) | Maximum virtual wait for admitted work: **12 ms → 4 ms**, with explicit rejections |
| [BFA-010 Stale cache invalidation](cases/bfa-010-stale-cache-invalidation/case.yaml) | Post-invalidation read revision: **1 → 2** |
| [BFA-011 Cache stampede](cases/bfa-011-cache-stampede/case.yaml) | Concurrent origin loads: **6 → 1**, all reads served |
| [BFA-012 Redis TTL command gap](cases/bfa-012-redis-ttl-gap/case.yaml) | Temporary keys left after virtual expiry: **1 → 0** |
| [BFA-013 Redis lease ownership](cases/bfa-013-redis-lease-ownership/case.yaml) | Successor lease: **deleted → preserved** |
| [BFA-014 Early message acknowledgement](cases/bfa-014-early-message-ack/case.yaml) | Effects after crash/reconnect: **0 → 1** |
| [BFA-015 Poison message requeue](cases/bfa-015-poison-message-requeue/case.yaml) | Healthy work processed in two delivery slots: **0 → 1** |
| [BFA-016 Out-of-order state events](cases/bfa-016-out-of-order-events/case.yaml) | Projection revision after old snapshot: **1 → 2** |
| [BFA-017 Replica read after write](cases/bfa-017-replica-read-after-write/case.yaml) | Writer's read revision: **1 → 2**; unrelated reads stay at 1 |
| [BFA-018 Pagination cursor ties](cases/bfa-018-pagination-cursor-tie/case.yaml) | Rows seen across two pages: **3 → 4** · [Newest-first SQLite companion](cases/bfa-018-pagination-cursor-tie/SQLITE-NEWEST-FIRST.md) |
| [BFA-019 Saga compensation](cases/bfa-019-saga-compensation/case.yaml) | Inventory recovered after failed payment: **1 → 2** |
| [BFA-020 Checkpoint resume gap](cases/bfa-020-checkpoint-off-by-one/case.yaml) | Durable sequence after restart: **ac → abc** |

## Architecture and stack

```mermaid
flowchart LR
  A["Case contract and schema"] --> B["Run the broken and fixed variants"]
  B --> C["Evaluate both against one invariant"]
  C --> D["CLI verdict and JSON evidence"]
  D --> E["Static Pages catalog"]
```

Python runs the fixtures; SQLite and in-process virtual schedules keep the default labs portable. PyYAML and jsonschema load and validate the contracts. GitHub Pages serves the generated HTML, CSS and optional JavaScript, not a database or a live service. [Design decisions](docs/ARCHITECTURE.md) · [Case schema](schemas/case.schema.json) · [Evidence schema](schemas/evidence.schema.json)

## Field guides and evidence explorer

- [Engineering case study: Designing a transactional outbox that survives a missed send](docs/case-studies/TRANSACTIONAL_OUTBOX.md)
- [Idempotency: count business effects](docs/guides/IDEMPOTENCY.md)
- [Distributed transactions: separate commit from delivery](docs/guides/DISTRIBUTED_TRANSACTIONS.md)
- [Compare observations in the browser](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-001-duplicate-payment/index.html#evidence). The viewer displays generated evidence; it doesn't execute the lab.

## Tests and reproducible measurements

```sh
uv run --locked pytest -q
uv run --locked bfa verify
uv run --locked python scripts/build_site.py
```

[CI workflow](.github/workflows/verify.yml) runs portable tests on Linux, Windows and macOS and checks separate [PostgreSQL fixtures](docs/POSTGRESQL.md). Separate [Redis companions](docs/REDIS.md) verify TTL and lease-owner command behavior; the message-broker schedules remain offline simulations. The builder refuses to publish evidence if a broken variant does not violate or a fixed variant does not hold. The table above reports reproducible fixture measurements, not production throughput, cross-engine equivalence, or exactly-once external delivery. For example, BFA-009's wait values use virtual time.

## Scope, maintenance and contribution

- **Safety:** local, synthetic data only. Do not treat the examples as audited production code, point adaptations at live systems, or post private logs. [Security policy and private reporting](SECURITY.md)
- **Limitations:** the CLI expects a checkout with its catalog and schemas. Real PostgreSQL checks cover only the named companions, not all twenty cases. First-run reviewer acceptance is separate from CI; the [v0.1.0 gates](docs/ROADMAP.md#30--60--90-checkpoints) still apply.
- **Help improve it:** report the first attempted setup, successful or blocked, on [Issue #7](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7). [Contributor guide](CONTRIBUTING.md) · [Pair on a regression test](CONTRIBUTING.md#pair-on-a-regression-test) · [Discussion](https://github.com/Parsa-Emami/backend-failure-atlas/discussions/9) · [Support](docs/SUPPORT.md)
- **Maintainer:** [Parsa Emami](https://github.com/Parsa-Emami). **License:** [Apache-2.0](LICENSE).
