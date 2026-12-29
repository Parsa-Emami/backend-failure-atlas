"""Keep GitHub's issue chooser and the first-run instructions in sync."""
from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[1]
FORMS = ROOT / ".github/ISSUE_TEMPLATE"
REPO = "https://github.com/Parsa-Emami/backend-failure-atlas"


def test_first_run_has_one_destination_across_entry_points():
    tracker = f"{REPO}/issues/7"
    chooser = yaml.safe_load((FORMS / "config.yml").read_text(encoding="utf-8"))
    assert chooser["blank_issues_enabled"] is True
    links = [entry["url"] for entry in chooser["contact_links"]]
    assert links.count(tracker) == 1
    assert f"{REPO}/security/policy" in links
    assert f"{REPO}/discussions/9" in links
    for name in ("README.md", "CONTRIBUTING.md", "docs/FIRST-RUN-REVIEW.md"):
        assert f"]({tracker})" in (ROOT / name).read_text(encoding="utf-8")


def test_first_run_hint_preserves_the_reproduction_form():
    form = yaml.safe_load((FORMS / "reproduction.yml").read_text(encoding="utf-8"))
    hint, *questions = form["body"]
    assert hint["type"] == "markdown"
    assert f"]({REPO}/issues/7)" in hint["attributes"]["value"]
    required = {q["id"] for q in questions if q.get("validations", {}).get("required")}
    assert {"case", "environment"} <= required


def test_readme_points_to_a_runnable_regression_task():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    guide = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "](CONTRIBUTING.md#pair-on-a-regression-test)" in readme
    assert "## Pair on a regression test" in guide
    commands = re.findall(r"^uv run --locked pytest -q (tests/\S+\.py)$", guide, re.M)
    assert commands
    for name in commands:
        assert (ROOT / name).is_file()
