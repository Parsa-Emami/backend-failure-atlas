"""Build a no-JavaScript, relocatable case catalog from contracts and evidence."""
from __future__ import annotations

import argparse
from html import escape
import json
from pathlib import Path
import shutil

from backend_failure_atlas.cli import evidence
from backend_failure_atlas.contracts import catalog, validate

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Parsa-Emami/backend-failure-atlas"


def dump(record: dict) -> str:
    return json.dumps(record, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def page(title: str, prefix: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Deterministic backend failures, tested invariants, and reusable regression recipes.">
<title>{escape(title)} · Backend Failure Atlas</title>
<link rel="stylesheet" href="{prefix}assets/atlas.css"></head>
<body><a class="skip" href="#main">Skip to content</a>
<header><nav aria-label="Primary"><a href="{prefix}index.html">BFA / Atlas</a>
<a href="{REPO}">Source on GitHub</a></nav></header>
<main id="main">{body}</main>
<footer>Backend Failure Atlas · Local fixtures, no production traffic · <a href="{REPO}/blob/main/LICENSE">Apache-2.0</a></footer>
</body></html>
"""


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build(output: Path) -> None:
    all_cases = catalog(ROOT)
    cards = []
    index = []
    for ident, case in all_cases.items():
        if case["status"] != "ready":
            continue
        directory = f'{ident.lower()}-{case["slug"]}'
        route = f"cases/{directory}/index.html"
        records = [evidence(ident, variant) for variant in ("broken", "fixed")]
        if [r["outcome"] for r in records] != ["invariant_violation", "invariant_holds"]:
            raise ValueError(f"{ident} has no valid broken/fixed proof")
        for record in records:
            validate(ROOT, "evidence", record)
            write(output / "cases" / directory / f'{record["variant"]}.json', dump(record))
        index.append({**case, "route": route})
        name, summary = escape(case["title"]), escape(case["summary"])
        cards.append(f'<li><span class="eyebrow">{ident} / {escape(case["engine"])}</span>'
                     f'<h2><a href="{route}">{name}</a></h2><p>{summary}</p></li>')
        cards_html = "".join(
            f'<section class="proof"><h2>{label} · {escape(record["outcome"].replace("_"," "))}</h2>'
            f'<p><a href="{record["variant"]}.json">Download {record["variant"]} JSON</a></p>'
            f'<pre tabindex="0"><code>{escape(dump(record["observed"]))}</code></pre></section>'
            for label, record in zip(("Broken", "Fixed"), records, strict=True)
        )
        workload = "".join(f"<li>{escape(step)}</li>" for step in case["workload"])
        refs = "".join(f'<li><a href="{escape(r["url"], quote=True)}">{escape(r["title"])}</a></li>'
                       for r in case["references"])
        recipe = "".join(f"<dt>{key.title()}</dt><dd>{escape(value)}</dd>"
                         for key, value in case["recipe"].items())
        companion = (f'<p><a href="{REPO}/blob/main/docs/POSTGRESQL.md">Run the optional real PostgreSQL companion</a></p>'
                     if ident == "BFA-005" else "")
        write(output / route, page(case["title"], "../../", f"""
<p class="eyebrow">{ident} / {escape(case["engine"])}</p><h1>{name}</h1><p class="lede">{summary}</p>
<section class="invariant"><h2>Invariant</h2><p>{escape(case["invariant"]["statement"])}</p>
<p><b>Measure:</b> {escape(case["invariant"]["metric"])}</p></section>
<div class="grid">{cards_html}</div>
<h2>Reproduce locally</h2><ol>{workload}</ol>
<pre tabindex="0"><code>uv sync --locked
uv run --locked bfa run {ident} broken
uv run --locked bfa run {ident} fixed
uv run --locked bfa verify {ident}</code></pre>
<p>The broken command deliberately exits 10; the fixed command must exit 0.</p>{companion}
<h2>Regression recipe</h2><dl>{recipe}</dl><h2>References</h2><ul>{refs}</ul>
<p><a href="{REPO}/tree/main/cases/{directory}">Read the case contract on GitHub</a></p>
"""))
    first = index[0]["route"]
    write(output / "index.html", page("Reproduce the failure", "./", f"""
<p class="eyebrow">Field guide / reproducible reliability labs</p>
<h1>Reproduce the failure.<br>Then prove the fix.</h1>
<p class="lede">Same workload. Same invariant. Two measured outcomes, with a regression recipe you can adapt.</p>
<p><a class="cta" href="{first}">Start with a duplicate payment →</a></p>
<p class="muted">{len(index)} executable cases · Python 3.11+ · Synthetic data only</p>
<h2>Case catalog</h2><ol class="catalog">{''.join(cards)}</ol>
<p><a href="case-index.json">Read the machine-readable catalog</a> ·
<a href="{REPO}/blob/main/CONTRIBUTING.md">Contribute a test or case</a></p>
"""))
    write(output / "case-index.json", dump({"schema_version": 1, "cases": index}))
    (output / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "site" / "atlas.css", output / "assets" / "atlas.css")
    write(output / ".nojekyll", "")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        parser.error("Output must be empty to prevent stale routes; select a fresh directory.")
    build(args.output)
