# Roadmap and acceptance gates

A date is a checkpoint, not permission to publish. “Built” means implemented in this branch; “accepted” also requires recorded external/remote evidence where specified.

| Phase | Outcome | Initial state |
| --- | --- | --- |
| BFA-00 | Repo, license, scope and explicit limits | Built |
| BFA-01 | Versioned case/evidence contracts, registry, scaffold and locked setup | Built |
| BFA-02 | CLI classifier, proof pairing and executable BFA-001 | Built |
| BFA-03 | Deterministic BFA-002 and BFA-003 | Built |
| BFA-04 | No-JS case catalog, proof JSON and subpath checks | Built |
| BFA-05 | Fork-safe CI and gated Pages workflow | Built; deployment evidence belongs to GitHub |
| BFA-06 | Governance, issue templates and first-fork instructions | Built |
| BFA-07 | Clean-machine trial and independent review | External acceptance pending |
| BFA-08 | Retry storm and migration cases; MVP acceptance | Both cases built; BFA-005 PostgreSQL proof automated; other engine parity and preview acceptance pending |
| BFA-09 | PostgreSQL deadlock (006), duplicate delivery (007) | Planned |
| BFA-10 | Transactional outbox (008), pool exhaustion (009) | Planned |
| BFA-11 | Tenant cache regression (010), release candidate checks | Planned |
| BFA-12 | Release and launch review | Planned |

## 30 / 60 / 90 checkpoints

- **30 days: preview.** At least three cases with exact evidence on a clean checkout; three independent reviewers across OS/toolchains; collect time to first valid failure and report setup gaps. If more than one-third of reviewers cannot reproduce without help, fix onboarding before adding more cases.
- **60 days: v0.1.0 MVP only if ready.** Five accepted cases; real PostgreSQL parity for applicable database lessons (separate reference fixtures, lock-vs-infra distinctions, local-only environment and cleanup); clean CI/Pages; notes linked to a verified commit. If gates fail, keep an untagged preview.
- **90 days: V1 candidate.** Ten accepted cases, ten repeatable trials per variant, clean runner and Pages checks, source/references review, independent contributor reproduces and submits a change, dependency and artifact inventory, explicit signed-release plan. Use a release candidate or remain on preview if gates fail.

## Backlog beyond the preview

1. **P0:** Collect clean Windows/macOS/Linux reports; store sanitized evidence in issues with permission.
2. **P0:** Add PostgreSQL parity with local roles/schemas and deterministic concurrent lock schedules. Extend the existing PostgreSQL migration fixture with additional arrival schedules, a longer backfill and version coverage. Label engine semantics separately.
3. **P1:** For deadlock use the same business intents without requiring the fixed path to repeat the deadlocking lock order. Treat SQLSTATE 40P01 distinctly; a connection error cannot establish a deadlock.
4. **P1:** Duplicate delivery/outbox fixtures should separate deduplication of committed effects from downstream delivery. Pool lab should measure queue wait and bounded acquisition; no load generation against endpoints.
5. **P1:** Cache case should use fake data, a scoped-key regression and documented cache semantics. Add Redis only if a distributed behavior cannot be modeled adequately or multiple accepted cases need it.
6. **P2:** Benchmark contributor setup, expand case browsing, add translations only with maintainers and validate links under forks. Keep one authoritative catalog.
