# Contributing to Backend Failure Atlas

## First fork

1. Fork and clone your copy, then create a focused branch.
2. Run `uv sync --locked`, `uv run --locked bfa verify BFA-001`, and `uv run --locked pytest -q`.
3. Try to explain the invariant before reading the fix. If a step is unclear, file a reproducible report with OS, Python/uv versions, commands, expected and observed outcomes, and sanitized evidence.
4. Open a small PR with one concrete change, the affected case, and the verification output. Useful first tasks: improve a regression explanation, test the clean-checkout guide on Windows/macOS, or review whether a case overstates what it proves.

## Add one case

```sh
uv run --locked python scripts/new_case.py auto cache-stampede "Cache stampede"
```

The command prints the new directory. `auto` picks the first unused ID in this checkout,
including existing drafts in its search. It cannot reserve an ID in another fork.
Check for conflicting IDs before opening a pull request. If you have an agreed ID,
supply it in place of `auto`.

The scaffold is draft-only. Fill its contract and cite primary documentation. Add an isolated workload returning measured facts and an invariant that both variants share. Register the ready case in the lab registry, update the README index, and add repeatability, exact negative/positive assertions and a meaningful error test. Keep financial data, credentials and production endpoints out of fixtures. Do not add sleeps to make a race “usually” reproduce.

```sh
uv run --locked bfa verify
uv run --locked pytest -q
uv run --locked python scripts/build_site.py
```

Review checks: same business intent and predicate, deterministic schedule, valid evidence, clean state and cleanup, honest scope, fork-safe CI, accessible/rebased docs. Maintainers decide whether to accept a case, document rejections and tradeoffs, and avoid asking contributors for endorsements or votes. Contributions are under the repository license. See the [code of conduct](CODE_OF_CONDUCT.md).
