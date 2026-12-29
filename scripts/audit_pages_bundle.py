"""Audit every published Atlas proof and compare two clean Pages bundles."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from jsonschema import ValidationError

from backend_failure_atlas.cli import evidence
from backend_failure_atlas.contracts import catalog, validate

ROOT = Path(__file__).resolve().parents[1]
OUTCOMES = {"broken": "invariant_violation", "fixed": "invariant_holds"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_object(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"Expected a JSON object: {path.name}")
    return value


def bundle_files(root):
    require(root.is_dir() and not root.is_symlink(), "Expected a real bundle directory")
    files = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        require(not path.is_symlink(), f"Unexpected symbolic link: {name}")
        if not path.is_dir():
            require(path.is_file(), f"Expected a regular file: {name}")
            files[name] = path
    require(bool(files), "Bundle contains no files")
    return files


def index(files, name, array):
    require(name in files, f"Missing {name}")
    value = read_object(files[name])
    require(type(value.get("schema_version")) is int and value["schema_version"] == 1,
            f"Unexpected schema version: {name}")
    rows = value.get(array)
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
            f"Expected object rows in {name}")
    return rows


def audit(files, root):
    ready = {ident: case for ident, case in catalog(root).items() if case["status"] == "ready"}
    expected_routes = {
        ident: f'cases/{ident.lower()}-{case["slug"]}/index.html'
        for ident, case in ready.items()
    }
    published = {}
    for row in index(files, "case-index.json", "cases"):
        ident = row.get("id")
        require(isinstance(ident, str) and ident in ready and ident not in published,
                "Unknown or duplicate case in case-index.json")
        require(row == {**ready[ident], "route": expected_routes[ident]},
                f"{ident}: published case metadata or route differs")
        published[ident] = row
    require(set(published) == set(ready), "Published case inventory differs from ready catalog")

    proofs = {
        route.replace("index.html", f"{variant}.json"): (ident, variant, outcome)
        for ident, route in expected_routes.items()
        for variant, outcome in OUTCOMES.items()
    }
    expected_case_files = set(proofs) | set(expected_routes.values())
    require({name for name in files if name.startswith("cases/")} == expected_case_files,
            "Published case files differ from exact expected HTML/JSON inventory")
    checked = set()
    for row in index(files, "evidence-index.json", "files"):
        name = row.get("path")
        require(isinstance(name, str) and name in proofs and name not in checked,
                "Unexpected or duplicate proof path in evidence-index.json")
        fields = ("case_id", "variant", "outcome")
        require(tuple(row.get(key) for key in fields) == proofs[name],
                f"{name}: index labels differ from expected case, variant or outcome")
        raw = files[name].read_bytes()
        require(type(row.get("bytes")) is int and row["bytes"] == len(raw)
                and row.get("sha256") == sha256(raw).hexdigest(),
                f"{name}: byte count or SHA-256 differs")
        document = read_object(files[name])
        validate(root, "evidence", document)
        require(tuple(document.get(key) for key in fields) == proofs[name],
                f"{name}: proof labels differ from expected case, variant or outcome")
        checked.add(name)
    require(checked == set(proofs), "Evidence index does not cover all expected proofs")
    return {"cases": len(ready), "proofs": len(checked)}


def repeat_proofs(files, root, run=evidence):
    """Compare live portable observations to the complete audited proof on disk."""
    count = 0
    for ident, case in sorted(catalog(root).items()):
        if case["status"] != "ready":
            continue
        for variant, outcome in OUTCOMES.items():
            name = f'cases/{ident.lower()}-{case["slug"]}/{variant}.json'
            expected = read_object(files[name])
            require(expected.get("engine") == case["engine"] and
                    expected.get("case_id") == ident and expected.get("variant") == variant and
                    expected.get("outcome") == outcome, f"{name}: wrong trial identity")
            canonical = json.dumps(expected, sort_keys=True, allow_nan=False)
            for trial in range(1, 11):
                current = run(ident, variant)
                require(json.dumps(current, sort_keys=True, allow_nan=False) == canonical,
                        f"{name}: trial {trial} differs from the published proof")
                count += 1
    require(count > 0, "No portable trials executed")
    return count


def compare(first, second):
    require(first.keys() == second.keys(), "Bundle file inventories differ between builds")
    for name in sorted(first):
        require(first[name].read_bytes() == second[name].read_bytes(),
                f"Bundle differs between builds: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    try:
        first, second = bundle_files(args.first), bundle_files(args.second)
        report = audit(first, ROOT)
        compare(first, second)
        trials = repeat_proofs(first, ROOT)
    except (OSError, ValidationError, ValueError) as exc:
        parser.exit(1, f"Pages bundle audit failed: {exc}\n")
    print(f"Audited {report['cases']} ready labs and {report['proofs']} indexed proofs; "
          f"{trials} fresh portable trials match the proofs; all {len(first)} bundle files are byte-identical.")


if __name__ == "__main__":
    sys.exit(main())
