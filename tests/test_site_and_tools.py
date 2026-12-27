from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

import pytest
import yaml

from backend_failure_atlas.contracts import catalog

ROOT = Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in {"href", "src"}:
                self.links.append(value)
            if name == "id":
                self.ids.add(value)


def test_site_subpath_and_evidence(tmp_path):
    out = tmp_path / "hosting-root" / "repo-fork"
    proc = subprocess.run([sys.executable, str(ROOT/"scripts/build_site.py"),
                           "--output", str(out)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    index = json.loads((out/"case-index.json").read_text())
    expected = {code for code, case in catalog(ROOT).items() if case["status"] == "ready"}
    assert {case["id"] for case in index["cases"]} == expected
    assert len(index["cases"]) == len(expected)
    home = (out / "index.html").read_text()
    assert home.count('class="case-card"') == len(expected)
    assert 'data-filters hidden' in home  # The whole catalog remains available without JS.
    for suffix in ("css", "js"):
        asset = out / "assets" / f"atlas.{suffix}"
        expected_name = f"atlas.{sha256(asset.read_bytes()).hexdigest()[:12]}.{suffix}"
        assert f"assets/{expected_name}" in home
        assert (asset.parent / expected_name).read_bytes() == asset.read_bytes()
    assert 'id="catalog"' in home
    assert home.count('class="button primary" href="cases/') == 1
    assert "Ledger entries for the same request key" in home
    assert "first scope effects" not in home
    assert 'id="clear-filters" disabled' in home
    manifest = json.loads((out / "evidence-index.json").read_text())
    assert manifest["schema_version"] == 1 and len(manifest["files"]) == 2 * len(expected)
    assert {(entry["case_id"], entry["variant"]) for entry in manifest["files"]} == {
        (ident, variant) for ident in expected for variant in ("broken", "fixed")
    }
    for entry in manifest["files"]:
        target = (out / entry["path"]).resolve()
        assert target.is_relative_to(out)
        proof = target.read_bytes()
        assert (len(proof), sha256(proof).hexdigest()) == (entry["bytes"], entry["sha256"])
        document = json.loads(proof)
        assert (document["case_id"], document["variant"], document["outcome"]) == (
            entry["case_id"], entry["variant"], entry["outcome"])
    for case in index["cases"]:
        page = (out / case["route"]).read_text()
        assert all(f'id="{anchor}"' in page for anchor in ("invariant", "evidence", "run", "recipe"))
        assert 'Download Broken JSON' in page and 'Download Fixed JSON' in page
        assert '<details class="observed-diff" open>' in page
        assert 'data-diff-toggle' in page and 'data-changed="true"' in page
        assert 'This view does not run the lab' in page
        assert page.index('comparison-compact') < page.index('id="evidence"')
        assert page.count('class="comparison comparison-compact"') == 1
        if case["id"] == "BFA-001":
            assert "Ledger entries for the same request key" in page
            assert re.search(r"<span>Broken</span><strong>3</strong>.*?<span>Fixed</span><strong>1</strong>", page, re.S)
        if case["id"] == "BFA-005":
            assert re.search(r"<span>Broken</span><strong>Blocked</strong>.*?<span>Fixed</span><strong>Served</strong>", page, re.S)
        parent = (out / case["route"]).parent
        for name, outcome in (("broken", "invariant_violation"),("fixed","invariant_holds")):
            ev = json.loads((parent / f"{name}.json").read_text())
            assert ev["outcome"] == outcome and ev["case_id"] == case["id"]

    for path in out.rglob("*.html"):
        html = Links()
        html.feed(path.read_text())
        for link in html.links:
            url = urlsplit(link)
            if url.scheme:
                assert url.scheme == "https"
                continue
            assert not url.path.startswith("/")
            target = (path.parent / url.path).resolve() if url.path else path
            assert target.is_relative_to(out) and target.is_file(), link
            if url.fragment:
                assert not url.path and url.fragment in html.ids
    assert subprocess.run([sys.executable, str(ROOT/"scripts/build_site.py"), "--output", str(out)],
                          capture_output=True).returncode == 2


def test_scaffold_draft_and_duplicate(tmp_path):
    script = tmp_path / "scripts/new_case.py"
    script.parent.mkdir()
    shutil.copy(ROOT/"scripts/new_case.py", script)
    (tmp_path/"cases").mkdir()
    shutil.copytree(ROOT/"cases/_template", tmp_path/"cases/_template")
    command = [sys.executable, str(script), "BFA-006", "deadlock", "Deadlock"]
    assert subprocess.run(command, capture_output=True).returncode == 0
    data = json.loads((tmp_path/"cases/bfa-006-deadlock/case.yaml").read_text())
    assert (data["id"], data["status"]) == ("BFA-006", "draft")
    assert subprocess.run(command, capture_output=True).returncode == 2


@pytest.mark.parametrize("slug", ["../escape", "a/b", "UpperCase", ""])
def test_scaffold_rejects_invalid_slugs(slug):
    assert subprocess.run([sys.executable, str(ROOT/"scripts/new_case.py"), "BFA-998", slug, "Bad"],
                          capture_output=True).returncode == 2


def test_workflow_pins_and_privilege_boundaries():
    data = yaml.load((ROOT/".github/workflows/verify.yml").read_text(), Loader=yaml.BaseLoader)
    assert "pull_request_target" not in data["on"]
    assert data["permissions"] == {"contents":"read"}
    deploy = data["jobs"]["deploy"]
    assert set(deploy["needs"]) == {"verify", "postgres", "redis"} and "refs/heads/main" in deploy["if"]
    assert "github.event_name != 'pull_request'" in deploy["if"]
    assert deploy["permissions"] == {"pages":"write","id-token":"write"}
    for job in data["jobs"].values():
        for step in job["steps"]:
            if "uses" in step:
                assert re.search(r"@[0-9a-f]{40}$",step["uses"])


def test_contributing_example_uses_a_free_id(tmp_path):
    script = tmp_path / "scripts/new_case.py"
    script.parent.mkdir()
    shutil.copy(ROOT / "scripts/new_case.py", script)
    cases = tmp_path / "cases"
    shutil.copytree(ROOT / "cases", cases)
    before = {path.name for path in cases.iterdir()}
    guide = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    example = next(line for line in guide.splitlines() if line.startswith("uv run --locked python scripts/new_case.py "))
    command = [sys.executable, str(script), *shlex.split(example)[5:]]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    draft = tmp_path / result.stdout.strip()
    assert draft.parent == cases and draft.name not in before
    record = json.loads((draft / "case.yaml").read_text(encoding="utf-8"))
    assert record["status"] == "draft"
    assert record["id"] not in catalog(ROOT)
    shutil.copytree(ROOT / "schemas", tmp_path / "schemas")
    assert catalog(tmp_path)[record["id"]] == record


def test_auto_skips_reserved_paths_and_stops_at_capacity(tmp_path):
    script = tmp_path / "scripts/new_case.py"
    script.parent.mkdir()
    shutil.copy(ROOT / "scripts/new_case.py", script)
    cases = tmp_path / "cases"
    shutil.copytree(ROOT / "cases/_template", cases / "_template")
    for number in range(1, 1000):
        if number != 42:
            (cases / f"bfa-{number:03d}-reserved").touch()
    command = [sys.executable, str(script), "auto", "example", "Example"]
    first = subprocess.run(command, capture_output=True, text=True)
    assert first.returncode == 0, first.stderr
    assert Path(first.stdout.strip()) == Path("cases/bfa-042-example")
    again = subprocess.run(command, capture_output=True, text=True)
    assert again.returncode == 2
    assert "No unused case ID" in again.stderr
