# Backend Failure Atlas

**Reproduce the failure. Run the same invariant against the fix. Take the regression recipe back to your codebase.**

Start with a payment intent whose response gets lost. The client retries, and a broken implementation records three effects for one key. The corrected implementation records one, replays the original intent, rejects a different payload and lets another tenant reuse the key independently.

[Browse the Atlas](https://parsa-emami.github.io/backend-failure-atlas/) · [Contribute](CONTRIBUTING.md) · [Roadmap and release gates](docs/ROADMAP.md)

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

Case contracts describe the schedule, assertion, cost and limits. The default database examples use SQLite. BFA-005 also has an [opt-in real PostgreSQL fixture](docs/POSTGRESQL.md); the other cases do not claim PostgreSQL parity. These cases are not production-load tests or evidence of exactly-once external charging. The retry simulator uses a virtual clock and a repeatable seed, not a network service.

## Help improve it

The most useful first contribution is running one case from a clean checkout and telling us whether the expected result was obvious. Fork if you want to adapt a recipe or submit a change; star only if it genuinely helps you find it again. [Contributor guide](CONTRIBUTING.md) · [Report a reproduction problem](https://github.com/Parsa-Emami/backend-failure-atlas/issues/new/choose)

**Status:** development preview, not a stable release. [Engineering decisions](docs/ARCHITECTURE.md) · [Apache-2.0](LICENSE)
