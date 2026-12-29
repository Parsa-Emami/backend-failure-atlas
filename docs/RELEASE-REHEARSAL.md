# Installing the development wheel

The development wheel includes all runnable case definitions and both JSON schemas.
The CLI uses these resources even outside a checkout. Editable installations read
the adjacent repository. Use an explicit `bfa --root /path/to/checkout verify`
to check a different catalog. A missing or invalid catalog fails verification.

On a disposable Linux host with uv and Python 3.12, run the following from a
clean checkout. Keep the temporary directory outside the repository.

```bash
set -euo pipefail
workspace="$(mktemp -d)"
trap 'rm -rf "$workspace"' EXIT
TZ=UTC PYTHONHASHSEED=1 uv build --wheel --out-dir "$workspace/one"
TZ=Pacific/Auckland PYTHONHASHSEED=2 uv build --wheel --out-dir "$workspace/two"
UV_PROJECT_ENVIRONMENT="$workspace/isolated" uv sync --locked --no-install-project --no-dev --python 3.12
uv pip install --offline --no-deps --python "$workspace/isolated/bin/python" "$workspace"/one/*.whl
python3 scripts/check_preview_wheel.py "$workspace"/one/*.whl "$workspace"/two/*.whl "$workspace/isolated/bin/bfa"
```

The check compares two builds, matches modules, license, schemas and cases
against the checkout and runs every installed pair in a temporary directory.
It checks the duplicate-payment exit codes with unrelated folders present and
requires an explicit invalid catalog to fail. The job summary includes the
checkout, every wheel member digest, lock digest and exact dependency versions
across all locked groups. This includes optional and development packages.
Build tooling and OS packages require separate inventory before release.

## Signed release plan

Keep the untagged preview while the [roadmap](ROADMAP.md) or
[first-run review](FIRST-RUN-REVIEW.md) has open requirements. Before promotion
the maintainer should freeze a reviewed main commit, validate native test jobs,
database matrices, inventory, licenses, build tools and the latest Pages
deployment, and record independent reviews against that revision.

A separate reviewed publication workflow should attest the exact wheel,
source archive and SBOM with GitHub artifact attestations from the protected
revision. Verify signer workflow, repository, source digest, SBOM contents and
each asset hash on a fresh host before publishing. Sign and verify the release
tag through the maintainer's established identity. Install the downloaded wheel
in an empty environment and repeat the installed checks against the same source.
Withhold promotion on any mismatch. Preserve original artifacts and report the
affected version if withdrawal is necessary. Never move a published tag.
No current preview artifact carries this release approval.
