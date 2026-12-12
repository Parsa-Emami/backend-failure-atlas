# Contributing to Backend Failure Atlas

## Start with one lab, no fork needed

- **Try it:** Use [Verify the first failure](README.md#verify-the-first-failure) from a clean clone. The browser demo is a preview, not a local result.
- **Share the first attempt:** Use [the short report template](docs/FIRST-RUN-REVIEW.md#report-on-issue-7) and comment on [Issue #7](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7). An install blocker is useful too. There is no need to open another issue or a PR. The [review protocol](docs/FIRST-RUN-REVIEW.md#review-and-release-handoff) explains which reports count as independent.
- **Report another reproducible problem:** Use the [Reproduction problem form](https://github.com/Parsa-Emami/backend-failure-atlas/issues/new/choose) with synthetic data only. Use the [security policy](SECURITY.md) for a private report rather than posting sensitive details.

## Open a focused pull request

1. Fork and clone your copy, then create a focused branch.
2. Run `uv sync --locked`, `uv run --locked bfa verify BFA-001`, and `uv run --locked pytest -q`.
3. Describe the problem, affected case and actual verification result. Useful first tasks include explaining a confusing step, improving a regression recipe, or checking whether a case overstates what it proves.

## Add one case

```sh
uv run --locked python scripts/new_case.py BFA-021 example-reliability-case "Example reliability case"
```

The scaffold is draft-only. Fill its contract and cite primary documentation. Add an isolated workload returning measured facts and an invariant that both variants share. Register the ready case in the lab registry, update the README index, and add repeatability, exact negative/positive assertions and a meaningful error test. Keep financial data, credentials and production endpoints out of fixtures. Do not add sleeps to make a race “usually” reproduce.

```sh
uv run --locked bfa verify
uv run --locked pytest -q
uv run --locked python scripts/build_site.py
```

Review checks: same business intent and predicate, deterministic schedule, valid evidence, clean state and cleanup, honest scope, fork-safe CI, accessible/rebased docs. Maintainers decide whether to accept a case, document rejections and tradeoffs, and avoid asking contributors for endorsements or votes. Contributions are under the repository license. See the [code of conduct](CODE_OF_CONDUCT.md).
