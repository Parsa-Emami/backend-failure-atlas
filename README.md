# Backend Failure Atlas

**Reproduce the failure. Run the same invariant against the fix. Take the regression recipe back to your codebase.**

Start with a payment intent whose response gets lost. The client retries, and a broken implementation records three effects for one key. The corrected implementation records one, replays the original intent, rejects a different payload and lets another tenant reuse the key independently.

[Browse the Atlas](https://parsa-emami.github.io/backend-failure-atlas/) · [Contribute](CONTRIBUTING.md) · [Roadmap](docs/ROADMAP.md) · [Support this project](docs/SUPPORT.md)

[Read the launch announcement and share what happened on your machine.](https://github.com/Parsa-Emami/backend-failure-atlas/discussions/9)

## Verify the first failure

Requires Git, [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11+. Dependency setup downloads locked packages. The labs then use synthetic inputs and temporary local SQLite storage or virtual time; no Docker, credentials, payment provider, or live traffic.

```sh
git clone https://github.com/Parsa-Emami/backend-failure-atlas.git
cd backend-failure-atlas
uv sync --locked
uv run --locked bfa run BFA-001 broken
uv run --locked bfa run BFA-001 fixed
uv run --locked bfa verify
```

Run the commands separately: the broken command deliberately exits **10** and reports `invariant_violation`; fixed exits **0** with `invariant_holds`. Exit **20** means a local dependency/environment problem and **30** means an unexpected test/contract problem. Neither is proof of the intended failure. `verify` succeeds only if every selected case violates the invariant when broken and holds when fixed.

Save one comparable JSON record with `uv run --locked bfa run BFA-001 fixed --evidence result.json`. Compare `observed` rather than interpreting any nonzero exit as a reproduced failure.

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

Case contracts describe the schedule, assertion, cost and limits. The default cases use SQLite or deterministic models. [Optional PostgreSQL companions](docs/POSTGRESQL.md) cover the applicable database behaviors separately; neither engine stands in for production load. These cases are not production-load tests or evidence of exactly-once external charging. The retry simulator uses a virtual clock and a repeatable seed, not a network service.

## Help improve it

The most useful first contribution is running one case from a clean checkout and telling us whether the expected result was obvious. Fork if you want to adapt a recipe or submit a change; star only if it genuinely helps you find it again. [Contributor guide](CONTRIBUTING.md) · [Independent first-run review](docs/FIRST-RUN-REVIEW.md) · [Submit a report](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7) · [First docs task](https://github.com/Parsa-Emami/backend-failure-atlas/issues/10)

**Status:** development preview, not a stable release. [Engineering decisions](docs/ARCHITECTURE.md) · [Apache-2.0](LICENSE)
