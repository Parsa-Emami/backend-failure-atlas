"""Build the Atlas catalog, case pages and reviewed JSON at any static base path."""
from __future__ import annotations

import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import shutil

from backend_failure_atlas.cli import evidence
from backend_failure_atlas.contracts import catalog, validate
from backend_failure_atlas.labs import POSTGRES_COMPANIONS

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Parsa-Emami/backend-failure-atlas"
GITHUB = """<svg viewBox="0 0 24 24" aria-hidden="true" width="18" height="18" fill="currentColor"><path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.86c-2.78.6-3.37-1.18-3.37-1.18-.45-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.61.07-.61 1 .07 1.53 1.03 1.53 1.03.9 1.53 2.34 1.09 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.56-1.11-4.56-4.95 0-1.09.39-1.99 1.03-2.69-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.02a9.59 9.59 0 0 1 5 0c1.91-1.29 2.74-1.02 2.74-1.02.55 1.38.21 2.4.1 2.65.64.7 1.03 1.6 1.03 2.69 0 3.85-2.34 4.7-4.57 4.95.36.31.68.92.68 1.85v2.75c0 .27.18.58.69.48A10 10 0 0 0 12 2Z"/></svg>"""
ARROW = '<span aria-hidden="true">↗</span>'
ENGINES = {"sqlite": "SQLite", "postgresql": "PostgreSQL", "simulation": "Simulation"}
# An editorial label only: values always come from the verified observations.
KEY_METRICS = {
    "BFA-001": ("first_scope_effects", "Ledger entries for the same request key", ""),
    "BFA-002": ("final", "Counter after both increments", ""),
    "BFA-003": ("reserved", "Reservations for the last unit", ""),
    "BFA-004": ("retry_attempts", "Retry attempts across the workload", ""),
    "BFA-005": ("foreground_write_served", "Foreground write", ""),
    "BFA-006": ("operations_completed", "Operations completed", ""),
    "BFA-007": ("first_message_effects", "Committed effects for the redelivered message", ""),
    "BFA-008": ("delivered_events", "Events delivered after restart", ""),
    "BFA-009": ("max_queue_wait_ms", "Longest wait for admitted work", " ms"),
    "BFA-010": ("first_read_revision", "Revision served after invalidation", ""),
    "BFA-011": ("origin_loads", "Origin loads on the same cache miss", ""),
    "BFA-012": ("remaining", "Records remaining after expiry", ""),
    "BFA-013": ("second_holder_preserved", "New holder preserved", ""),
    "BFA-014": ("effects", "Durable effects after restart", ""),
    "BFA-015": ("processed_good", "Healthy messages processed", ""),
    "BFA-016": ("revision", "Final stored revision", ""),
    "BFA-017": ("writer_reads", "Revision visible to the writer", ""),
    "BFA-018": ("rows_seen", "Rows seen across both pages", ""),
    "BFA-019": ("available", "Units available after compensation", ""),
    "BFA-020": ("committed", "Items committed after restart", ""),
}



def versioned_asset(name: str) -> str:
    path = ROOT / "site" / name
    fingerprint = sha256(path.read_bytes()).hexdigest()[:12]
    return f"{path.stem}.{fingerprint}{path.suffix}"


def dump(record: dict) -> str:
    return json.dumps(record, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def page(title: str, prefix: str, body: str, *, home: bool = False, description: str = "") -> str:
    desc = escape(description or "Executable backend failure labs with checked invariants and reusable regression recipes.", quote=True)
    catalog_href = "#catalog" if home else f"{prefix}index.html"
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{desc}">
<meta property="og:title" content="{escape(title, quote=True)} · Backend Failure Atlas">
<meta property="og:description" content="{desc}">
<meta name="theme-color" content="#11121a">
<title>{escape(title)} · Backend Failure Atlas</title>
<link rel="icon" href="{prefix}assets/atlas.svg" type="image/svg+xml">
<link rel="stylesheet" href="{prefix}assets/{versioned_asset("atlas.css")}">
<script src="{prefix}assets/{versioned_asset("atlas.js")}" defer></script></head>
<body><a class="skip" href="#main">Skip to content</a>
<header class="top"><nav class="shell top-inner" aria-label="Primary">
<a class="brand" href="{prefix}index.html"><img src="{prefix}assets/atlas.svg" width="30" height="30" alt=""><span>Backend Failure <b>Atlas</b></span></a>
<div class="top-links"><a href="{catalog_href}">Cases</a><a class="repo" href="{REPO}">{GITHUB}<span>GitHub</span></a></div></nav></header>
<main id="main">{body}</main>
<footer class="footer"><div class="shell footer-inner"><div><a class="brand" href="{prefix}index.html"><img src="{prefix}assets/atlas.svg" width="26" height="26" alt=""><span>Backend Failure <b>Atlas</b></span></a><p>Experiments run on synthetic data. No production traffic.</p></div>
<div class="footer-links"><a href="{REPO}/blob/main/LICENSE">Apache-2.0</a><a href="{REPO}/discussions/9">Discussions</a><a href="{REPO}/blob/main/docs/ROADMAP.md">Roadmap</a></div></div></footer>
</body></html>
"""


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def evidence_card(record: dict) -> str:
    variant = record["variant"]
    label, detail = ("Broken", "Invariant violated") if variant == "broken" else ("Fixed", "Invariant holds")
    return f"""<article class="proof {variant}">
<div class="proof-head"><div><span class="state">{detail}</span><h3>{label} run</h3></div>
<a class="text-link" href="{variant}.json" download>Download {label} JSON <span aria-hidden="true">↓</span></a></div>
<pre tabindex="0" aria-label="{label} run observed values"><code>{escape(dump(record["observed"]))}</code></pre></article>"""


def comparison_values(case: dict, records: list[dict]) -> tuple[str, str, str]:
    observed = [r["observed"] for r in records]
    selected = KEY_METRICS.get(case["id"])
    if not selected:
        return "Invariant result", "Violated", "Holds"
    key, label, unit = selected
    values = [entry[key] for entry in observed]
    if key == "foreground_write_served":
        return label, *("Served" if v is True else "Blocked" for v in values)
    return label, *(f"{json.dumps(v) if isinstance(v, bool) else v}{unit}" for v in values)


def comparison_markup(case: dict, records: list[dict], *, compact: bool = False) -> str:
    label, broken, fixed = map(escape, comparison_values(case, records))
    return f"""<figure class="comparison{' comparison-compact' if compact else ''}">
<figcaption class="metric-label">{label}</figcaption>
<div class="visual-numbers"><div class="broken"><span>Broken</span><strong>{broken}</strong></div>
<div class="change" aria-hidden="true">→</div><div class="fixed"><span>Fixed</span><strong>{fixed}</strong></div></div>
</figure>"""



def observed_table(records: list[dict]) -> str:
    broken, fixed = (record["observed"] for record in records)
    missing = object()
    def cell(value):
        if value is missing:
            return '<span class="absent">Not recorded</span>'
        return "<code>" + escape(json.dumps(value, ensure_ascii=False, sort_keys=True)) + "</code>"
    rows = []
    changes = 0
    for key in sorted(broken.keys() | fixed.keys()):
        left, right = broken.get(key, missing), fixed.get(key, missing)
        # Python equates True with 1. JSON evidence treats those as distinct.
        same = left is not missing and right is not missing and json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)
        changes += not same
        rows.append(f'<tr data-changed="{str(not same).lower()}"><th scope="row">{escape(key)}</th>'
                    f'<td>{cell(left)}</td><td>{cell(right)}</td><td>{"Same" if same else "Changed"}</td></tr>')
    return f"""<details class="observed-diff" open>
<summary>Compare observed fields</summary>
<p>Recorded evidence only. This view does not run the lab.</p>
<label class="diff-filter" hidden><input type="checkbox" data-diff-toggle> Show only changed fields</label>
<p class="diff-status" data-diff-status role="status">{changes} of {len(rows)} fields changed</p>
<div class="diff-scroll" role="region" tabindex="0" aria-label="Scrollable observed fields table"><table>
<caption class="sr-only">Broken and fixed observations for the same invariant</caption>
<thead><tr><th scope="col">Field</th><th scope="col">Broken</th><th scope="col">Fixed</th><th scope="col">Comparison</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></details>"""


def featured_panel(case: dict, records: list[dict]) -> str:
    return f"""<aside class="feature" aria-label="Featured case proof"><div class="feature-top"><span class="signal"><span aria-hidden="true"></span> PAIRED EVIDENCE</span>
<span>{escape(case["id"])}</span></div><div class="feature-inner"><p class="overline">Featured experiment</p><h2>{escape(case["title"])}</h2>
{comparison_markup(case, records)}<div class="same-line">Same workload <span>·</span> Same invariant</div></div>
<div class="feature-note">Recorded fixture <span> · </span> No installation needed to compare</div></aside>"""


def case_page(case: dict, records: list[dict], prev: dict | None, following: dict | None) -> str:
    ident, title = escape(case["id"]), escape(case["title"])
    summary = escape(case["summary"])
    anchor = case["route"].split("/")[1]
    engine = escape(ENGINES.get(case["engine"], case["engine"]))
    workload = "".join(f"<li>{escape(step)}</li>" for step in case["workload"])
    refs = "".join(f'<li><a href="{escape(r["url"], quote=True)}">{escape(r["title"])} {ARROW}</a></li>'
                   for r in case["references"])
    recipe = "".join(f"<div><dt>{escape(key.title())}</dt><dd>{escape(value)}</dd></div>"
                      for key, value in case["recipe"].items())
    companion = (f'<a class="button secondary" href="{REPO}/blob/main/docs/POSTGRESQL.md">Optional PostgreSQL labs {ARROW}</a>'
                 if case["id"] in POSTGRES_COMPANIONS else "")
    neighbors = []
    for label, neighbor in (("Previous case", prev), ("Next case", following)):
        if neighbor:
            neighbors.append(f'<a href="../../{neighbor["route"]}"><span>{label}</span><strong>{escape(neighbor["title"])}</strong></a>')
    pager = f'<nav class="pager" aria-label="Adjacent cases">{"".join(neighbors)}</nav>' if neighbors else ""
    return page(case["title"], "../../", f"""
<div class="shell case-shell">
<ol class="breadcrumb" aria-label="Breadcrumb"><li><a href="../../index.html">Case atlas</a></li><li aria-current="page">{ident}</li></ol>
<header class="case-hero"><div class="case-heading"><p class="overline">{ident} <span> / </span> {engine}</p><h1>{title}</h1><p class="lede">{summary}</p></div>{comparison_markup(case, records, compact=True)}</header>
<nav class="section-nav" aria-label="In this experiment"><a href="#invariant">Invariant</a><a href="#evidence">Evidence</a><a href="#run">Run locally</a><a href="#recipe">Recipe</a></nav>
<section class="invariant" id="invariant"><p class="overline">01 / The rule</p><h2>What should hold</h2>
<p>{escape(case["invariant"]["statement"])}</p><p class="metric"><strong>Measure</strong> {escape(case["invariant"]["metric"])}</p></section>
<section class="case-section" id="evidence"><p class="overline">02 / The result</p><h2>Compare the evidence</h2>
<p class="section-intro">Both variants run against the same invariant. The values below come from the reproducible fixtures.</p>
{observed_table(records)}
<div class="proof-grid">{"".join(evidence_card(record) for record in records)}</div></section>
<section class="case-section run-grid" id="run"><div><p class="overline">03 / The workflow</p><h2>Run it locally</h2>
<p class="section-intro">Install Python 3.11+ and uv, then open a terminal in the project checkout.</p><ol class="steps">{workload}</ol></div>
<div class="terminal"><div class="terminal-head"><span>Shell · project root</span><button type="button" data-copy="commands" hidden>Copy commands</button></div>
<pre tabindex="0" aria-label="Commands"><code id="commands">uv sync --locked
uv run --locked bfa run {ident} broken
uv run --locked bfa run {ident} fixed
uv run --locked bfa verify {ident}</code></pre>
<p>Run separately: broken exits <code>10</code>; fixed exits <code>0</code>.</p><span class="sr-only" data-copy-status role="status"></span></div></section>
<section class="case-section" id="recipe"><p class="overline">04 / The takeaway</p><h2>Regression recipe</h2><dl class="recipe">{recipe}</dl>
<div class="case-actions"><a class="button secondary" href="{REPO}/tree/main/cases/{anchor}">Case source {ARROW}</a>{companion}</div>
<h3>References</h3><ul class="references">{refs}</ul></section>{pager}</div>
""", description=case["summary"])


def build(output: Path) -> None:
    index = []
    results = {}
    evidence_files = []
    for ident, case in catalog(ROOT).items():
        if case["status"] != "ready":
            continue
        directory = f'{ident.lower()}-{case["slug"]}'
        route = f"cases/{directory}/index.html"
        records = [evidence(ident, variant) for variant in ("broken", "fixed")]
        if [r["outcome"] for r in records] != ["invariant_violation", "invariant_holds"]:
            raise ValueError(f"{ident} has no valid broken/fixed proof")
        for record in records:
            validate(ROOT, "evidence", record)
            proof_path = f'cases/{directory}/{record["variant"]}.json'
            write(output / proof_path, dump(record))
            actual = (output / proof_path).read_bytes()
            evidence_files.append({"path": proof_path, "case_id": ident, "variant": record["variant"],
                                   "outcome": record["outcome"], "sha256": sha256(actual).hexdigest(),
                                   "bytes": len(actual)})
        index.append({**case, "route": route})
        results[ident] = records
    if not index:
        raise ValueError("The atlas needs at least one ready case.")

    cards = []
    for offset, case in enumerate(index):
        ident, engine = escape(case["id"]), escape(case["engine"])
        route, title, summary = case["route"], escape(case["title"]), escape(case["summary"])
        engine_label = escape(ENGINES.get(case["engine"], case["engine"]))
        cards.append(f"""<li class="case-card" data-engine="{engine}">
<a class="case-card-inner" href="{route}">
<div class="card-meta"><span>{ident}</span><span class="engine">{engine_label}</span></div>
<h3>{title}</h3><p>{summary}</p>
<div class="card-link">View experiment <span aria-hidden="true">↗</span></div></a></li>""")
        write(output / route, case_page(case, results[case["id"]], index[offset - 1] if offset else None,
                                        index[offset + 1] if offset + 1 < len(index) else None))

    first = index[0]
    options = "".join(f'<option value="{escape(k, quote=True)}">{escape(ENGINES.get(k, k))}</option>'
                      for k in sorted({c["engine"] for c in index}))
    write(output / "index.html", page("Reproduce the failure", "./", f"""
<div class="hero-wrap"><section class="hero shell" aria-labelledby="hero-title"><div class="hero-copy">
<p class="overline"><span class="live-dot" aria-hidden="true"></span> Open-source field guide <span class="sep">/</span> Reliability engineering</p>
<h1 id="hero-title">Reproduce the failure.<br><span>Then prove the fix.</span></h1>
<p class="lede">Run small backend experiments with real, comparable evidence. Bring the same regression check back to your own codebase.</p>
<div class="hero-actions"><a class="button primary" href="{first["route"]}">See proof: {escape(first["title"])} <span aria-hidden="true">→</span></a><a class="button secondary" href="#catalog">Browse all {len(index)} cases <span aria-hidden="true">↓</span></a></div>
<ul class="hero-facts"><li><strong>{len(index):02}</strong> executable labs</li><li><strong>02</strong> runs per case</li><li><strong>JSON</strong> evidence</li></ul></div>
{featured_panel(first, results[first["id"]])}</section></div>
<section id="catalog" class="shell catalog-section" aria-labelledby="catalog-title"><div class="section-heading">
<div><p class="overline">The catalog</p><h2 id="catalog-title">Pick a failure to study.</h2></div>
<p>Every case includes observed values, a repeatable workload and a fix you can reason about.</p></div>
<div class="filters" data-filters hidden>
<label>Find a case<input id="search" type="search" placeholder="Try retry, migration, BFA-001"></label><label>Engine<select id="engine"><option value="">All engines</option>{options}</select></label><button type="button" id="clear-filters" disabled>Clear filters</button>
</div><p class="result-count" id="result-count" role="status">{len(index)} cases</p>
<p class="no-results" id="no-results" hidden>No matching case. Try a broader search or another engine.</p>
<ul class="catalog">{"".join(cards)}</ul>
<a class="text-link index-link" href="case-index.json">Machine-readable catalog <span aria-hidden="true">↓</span></a>
<a class="text-link index-link" href="evidence-index.json">Evidence file checksums <span aria-hidden="true">↓</span></a></section>
<section class="shell"><div class="community"><div><p class="overline">Built in the open</p><h2>Help make the failures useful.</h2>
<p>Run a lab, improve an explanation, or contribute a reproducible case. Start with a small change.</p></div>
<div class="community-actions"><a class="button primary" href="{REPO}/blob/main/CONTRIBUTING.md">Contributing guide {ARROW}</a><a class="text-link" href="{REPO}/issues/7">Try the first contributor task {ARROW}</a><a class="text-link" href="{REPO}/blob/main/docs/SUPPORT.md">Support the project {ARROW}</a></div></div></section>
""", home=True))
    write(output / "case-index.json", dump({"schema_version": 1, "cases": index}))
    write(output / "evidence-index.json", dump({"schema_version": 1, "scope": "generated portable fixture observations; not signed provenance", "files": evidence_files}))
    (output / "assets").mkdir(parents=True, exist_ok=True)
    for name in ("atlas.css", "atlas.js", "atlas.svg"):
        # Retain stable aliases for cached pages from pre-fingerprint releases.
        shutil.copyfile(ROOT / "site" / name, output / "assets" / name)
        if name in {"atlas.css", "atlas.js"}:
            shutil.copyfile(ROOT / "site" / name, output / "assets" / versioned_asset(name))
    write(output / ".nojekyll", "")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        parser.error("Output must be empty to prevent stale routes; select a fresh directory.")
    build(args.output)
