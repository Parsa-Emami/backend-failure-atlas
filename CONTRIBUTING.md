# Contributing to Backend Failure Atlas

## Try the first lab without a fork

Follow [Verify the first failure](README.md#verify-the-first-failure) in a clean
checkout. Run the broken and fixed commands separately. The browser preview
shows recorded results, so it cannot establish what ran on your machine.

Share [your first attempt](docs/FIRST-RUN-REVIEW.md#report-on-issue-7) on
[Issue #7](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7).
A setup blocker is useful too. Remove usernames, local paths and credentials.
Keep assisted attempts separate from the [independent review](docs/FIRST-RUN-REVIEW.md#review-and-release-handoff).

For a different reproducible problem, use the [reproduction form](https://github.com/Parsa-Emami/backend-failure-atlas/issues/new?template=reproduction.yml)
with synthetic data. Follow the [security policy](SECURITY.md) for private reports.

## Open a focused pull request

1. Fork the repository, clone your fork and create a branch.
2. Run `uv sync --locked`, `uv run --locked bfa verify BFA-001` and `uv run --locked pytest -q`.
3. Describe the affected case, the observed behavior and the checks you ran.

## Pair on a regression test

Start with the [newest-first SQLite fixture](cases/bfa-018-pagination-cursor-tie/SQLITE-NEWEST-FIRST.md).
What should happen if a client reads two rows, then asks for three on the next page?

```sh
uv run --locked pytest -q tests/test_bfa018_newest_first_pagination.py
```

One contributor can write a failing example using the timestamp-only query.
The other can check the same schedule with the composite cursor. Use page
sizes 2, 3, 1 and 2 on the unchanged fixture. The expected IDs are
`[4, 3]`, `[2, 1, 6]`, `[5]` and `[]`. Check the exact order and termination.
Include both observations in one focused PR. You can also work solo.

Describe each person's contribution. Keep separate commits for separate work.
For a change written together, agree on credit before committing and use
[GitHub's co-author format](https://docs.github.com/en/pull-requests/how-tos/commit-changes/creating-a-commit-with-multiple-authors)
with the address each person chooses, such as their GitHub no-reply address.
Keep personal email addresses out of issue and PR descriptions.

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
