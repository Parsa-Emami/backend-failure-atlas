import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
AUDIT = runpy.run_path(str(ROOT / "scripts/audit_pages_bundle.py"))


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    out = tmp_path_factory.mktemp("audit-bundle")
    subprocess.run([sys.executable, str(ROOT / "scripts/build_site.py"),
                    "--output", str(out)], check=True)
    return AUDIT["bundle_files"](out)


def test_real_bundle_covers_ready_cases(generated):
    count = AUDIT["audit"](generated, ROOT)
    assert count["cases"] > 0
    assert count["proofs"] == count["cases"] * 2


@pytest.mark.parametrize(("case", "error"), [
    ("duplicate", "duplicate proof path"),
    ("unindexed", "does not cover all expected proofs"),
    ("wrong_hash", "byte count or SHA-256 differs"),
    ("wrong_outcome", "index labels differ"),
    ("orphan", "case files differ"),
])
def test_rejects_evidence_drift(tmp_path, generated, case, error):
    files = generated.copy()
    index = json.loads(files["evidence-index.json"].read_text(encoding="utf-8"))
    row = index["files"][0]
    if case == "duplicate":
        index["files"].append(row.copy())
    elif case == "unindexed":
        index["files"].pop()
    elif case == "wrong_hash":
        row["sha256"] = "0" * 64
    elif case == "wrong_outcome":
        row["outcome"] = "invariant_holds"
    else:
        files["cases/unused/extra.json"] = files[row["path"]]
    files["evidence-index.json"] = tmp_path / "fixture.json"
    files["evidence-index.json"].write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        AUDIT["audit"](files, ROOT)


def test_bundle_comparison_detects_added_files_and_content_drift(tmp_path):
    left, right = tmp_path / "left", tmp_path / "right"
    left.write_bytes(b"one")
    right.write_bytes(b"one")
    AUDIT["compare"]({"index.html": left}, {"index.html": right})
    with pytest.raises(ValueError, match="inventories differ"):
        AUDIT["compare"]({"index.html": left}, {"index.html": right, "extra": right})
    right.write_bytes(b"two")
    with pytest.raises(ValueError, match="Bundle differs between builds"):
        AUDIT["compare"]({"index.html": left}, {"index.html": right})


def test_audit_workflow_is_read_only_and_pinned():
    path = ROOT / ".github/workflows/pages-reproducibility.yml"
    source = path.read_text(encoding="utf-8")
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"pull_request", "push"}
    assert workflow["on"]["push"] == {"branches": ["main"]}
    assert workflow["permissions"] == {"contents": "read"}
    for job in workflow["jobs"].values():
        assert "permissions" not in job
        assert "environment" not in job
        for step in job["steps"]:
            if "uses" in step:
                assert re.search(r"@[0-9a-f]{40}$", step["uses"])
                if step["uses"].startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] == "false"
    assert "secrets." not in source


def test_tenth_trial_detects_observation_drift_even_with_same_verdict(generated):
    trials = []

    def changed(ident, variant):
        trials.append((ident, variant))
        result = AUDIT["evidence"](ident, variant)
        if len(trials) == 10:
            result["observed"]["unexpected"] = True
        return result

    with pytest.raises(ValueError, match="trial 10 differs"):
        AUDIT["repeat_proofs"](generated, ROOT, changed)
    assert len(trials) == 10 and len(set(trials)) == 1
