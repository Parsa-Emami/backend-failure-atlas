# Code quality: evidence is a pair, not a collection

The portable runner, PostgreSQL and Redis companions, and Pages builder now distinguish three questions: is an individual record schema-valid, does it belong to the requested case/engine/variant, and did the expected broken/fixed comparison hold? The same shared validator checks full cardinality and ordered identity before accepting a verdict. A schema-valid result from another case or engine cannot certify the requested pair. A well-formed but unsuccessful provider comparison remains inspectable and still exits 30; a malformed pair is not emitted as evidence.

## Run the evidence boundary checks

```sh
uv sync --locked --group quality
uv run --locked pytest -q
uv run --locked bfa verify
uv run --locked --group quality ruff check src/backend_failure_atlas/cli.py src/backend_failure_atlas/pairs.py scripts/build_site.py tests/test_pair_contract.py tests/test_module_boundaries.py
uv run --locked --group quality ruff format --check src/backend_failure_atlas/pairs.py tests/test_pair_contract.py tests/test_module_boundaries.py
```

The locked Ruff dependency is developer-only. CI lints the changed paths and enforces formatting on the new module and tests, not the entire historical source tree. The static dependency test checks imports among the in-package top-level modules, including nested import statements; it does not model dynamic imports or packages outside this repository. Linux, Windows and macOS portable runs plus separate native backend jobs continue through the existing workflow.

## Review and remaining debt

- Reviewers should confirm that pairing identity is checked before displaying results, and that invalid pairs still fail closed.
- Keep individual schema version, output order, valid evidence contents, and exit-code rules compatible.
- A full-tree formatting migration or package-wide type checker would create broader changes. Treat this boundary as a baseline, not evidence that all historic modules meet it.
- CI is not independent human review, external provider behavior or production capacity proof.
