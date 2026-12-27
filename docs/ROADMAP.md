# Roadmap and acceptance gates

A date is a checkpoint, not permission to publish. “Built” means implemented in this branch; “accepted” also requires recorded external/remote evidence where specified.

| Phase | Outcome | Initial state |
| --- | --- | --- |
| BFA-00 | Repo, license, scope and explicit limits | Built |
| BFA-01 | Versioned case/evidence contracts, registry, scaffold and locked setup | Built |
| BFA-02 | CLI classifier, proof pairing and executable BFA-001 | Built |
| BFA-03 | Deterministic BFA-002 and BFA-003 | Built |
| BFA-04 | Static case catalog, proof JSON, accessible search and subpath checks | Built; reading remains available without JavaScript |
| BFA-05 | Fork-safe CI and gated Pages workflow | Built; deployment evidence belongs to GitHub |
| BFA-06 | Governance, issue templates and first-fork instructions | Built |
| BFA-07 | Clean-runner test matrix and independent review | Runner checks automated; [independent first-run protocol](FIRST-RUN-REVIEW.md), reports tracked in [#7](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7) |
| BFA-08 | Retry storm, migration, applicable PostgreSQL companions and MVP acceptance | Cases and companion checks implemented; independent preview acceptance pending |
| BFA-09 | Deadlock (006) and duplicate delivery (007) | Built; see the engine-specific acceptance notes |
| BFA-10 | Transactional outbox (008), pool exhaustion (009) | Built as local reliability fixtures |
| BFA-11 | Stale cache invalidation (010), release candidate checks | Local cache freshness fixture built; release gates remain separate |
| BFA-12 | Release and launch review | Public introduction posted; no stable release before external acceptance |

## 30 / 60 / 90 checkpoints

- **30 days: preview.** At least three cases with exact evidence on a clean checkout; three independent reviewers across OS/toolchains; collect time to first valid failure and report setup gaps. If more than one-third of reviewers cannot reproduce without help, fix onboarding before adding more cases.
- **60 days: v0.1.0 MVP only if ready.** Five accepted cases; real PostgreSQL parity for applicable database lessons (separate reference fixtures, lock-vs-infra distinctions, local-only environment and cleanup); clean CI/Pages; notes linked to a verified commit. If gates fail, keep an untagged preview.
- **90 days: V1 candidate.** Ten accepted cases, ten repeatable trials per variant, clean runner and Pages checks, source/references review, independent contributor reproduces and submits a change, dependency and artifact inventory, explicit signed-release plan. Use a release candidate or remain on preview if gates fail.

## Backlog beyond the preview

1. **P0:** Collect clean Windows/macOS/Linux reports from people who did not build the project; store sanitized evidence in issues with permission.
2. **P0:** Verify the [BFA-005 arrival matrix](POSTGRESQL.md#three-migration-arrival-windows) on each supported major. The opt-in fixture covers first, middle and last arrivals over 257 rows. Treat different database modes and SQLSTATEs as separate observed evidence.
3. **P1:** Turn useful report feedback into onboarding fixes and validate case recipes with external educators and maintainers. Run a measured accessibility review and asset inventory before a release candidate.
4. **P1:** Expand deterministic fixtures only when they add an observable, transferable lesson. The cache model is limited to freshness of one synthetic data item and neither runs Redis nor models an authorization flaw.
5. **P2:** Add translations only with maintainers and validate links under forks. Keep one authoritative catalog.
