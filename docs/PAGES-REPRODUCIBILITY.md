# Atlas Pages reproducibility

The **Atlas Pages reproducibility** workflow is a read-only validation check, not a deployment or signature. It builds the checked-out code twice into fresh directories on one Linux runner with different time zone and Python hash seeds, then compares the full file inventories and every byte. Its check summary includes the actual checkout SHA (GitHub's synthetic merge SHA on a pull request) and the observed file, ready-case and evidence counts.

The audit independently compares the site case index to the executable catalog, requires exactly one page and two indexed evidence files per ready lab, and checks each evidence file's size, hash, schema, variant and documented outcome. It does not prove independent Windows or macOS acceptance, optional-service parity, cross-runner reproducibility, signed provenance, or equality to the live Pages site. A green result does not replace any release or deployment gate.

To reproduce from a clean checkout, use two new output directories:

```sh
uv sync --locked --python 3.12
TZ=UTC PYTHONHASHSEED=1 uv run --locked python scripts/build_site.py --output /tmp/atlas-build-one
TZ=Pacific/Auckland PYTHONHASHSEED=2 uv run --locked python scripts/build_site.py --output /tmp/atlas-build-two
uv run --locked python scripts/audit_pages_bundle.py /tmp/atlas-build-one /tmp/atlas-build-two
```

No secrets, credential persistence, deployment permissions or artifact writes are needed. The pre-existing cross-platform, PostgreSQL, Redis and Pages deployment workflow remains separate.

After both builds match, the same command executes ten new trials for each
portable case and variant. It compares the entire JSON record, including
observations and diagnostics, against the audited proof. Any difference stops
the check and identifies the case, variant and trial. The total excludes the
two site builds and does not count PostgreSQL or Redis companion runs.
