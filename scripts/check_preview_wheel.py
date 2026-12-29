"""Compare reproducible wheel builds to the checkout and exercise installed bfa."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "backend_failure_atlas"


def require(value, message):
    if not value:
        raise ValueError(message)


def inventory(first, second):
    digest = sha256(first.read_bytes()).hexdigest()
    require(first.name == second.name and first.resolve() != second.resolve(), "two wheel builds required")
    require(digest == sha256(second.read_bytes()).hexdigest(), "wheel builds differ")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    info = f"{PACKAGE}-{version}.dist-info"
    sources = {f"{PACKAGE}/{p.name}": p for p in (ROOT / "src" / PACKAGE).glob("*.py")}
    cases = sorted(ROOT.glob("cases/bfa-*/case.yaml"))
    for path in [*cases, *ROOT.glob("schemas/*.schema.json")]:
        sources[f"{PACKAGE}/data/{path.relative_to(ROOT).as_posix()}"] = path
    sources[f"{info}/licenses/LICENSE"] = ROOT / "LICENSE"
    metadata = {f"{info}/{suffix}" for suffix in ("METADATA", "WHEEL", "entry_points.txt", "RECORD")}
    with ZipFile(first) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate wheel member")
        require(set(names) == set(sources) | metadata, "unexpected or missing wheel members")
        for key, path in sources.items():
            require(archive.read(key) == path.read_bytes(), f"wheel content differs for {key}")
        hashes = {name: sha256(archive.read(name)).hexdigest() for name in sorted(names)}
    lock = (ROOT / "uv.lock").read_bytes()
    deps = sorted(f"{p['name']}=={p['version']}" for p in tomllib.loads(lock.decode())["package"]
                  if p["name"] != "backend-failure-atlas")
    ids = sorted(p.parent.name[:7].upper() for p in cases)
    return {"wheel": first.name, "sha256": digest, "members": hashes,
            "uv_lock_sha256": sha256(lock).hexdigest(), "locked_packages_all_groups": deps,
            "case_ids": ids}


def smoke(command, expected_ids):
    """An installed CLI must neither require nor implicitly trust a caller's checkout."""
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONUTF8="1")
    env.pop("PYTHONPATH", None)
    with tempfile.TemporaryDirectory() as folder:
        def run(*args, code=0):
            p = subprocess.run([command, *args], env=env, cwd=folder, capture_output=True,
                               encoding="utf-8", timeout=120)
            require(p.returncode == code, f"{args} exited {p.returncode}: {p.stderr[:300]}")
            return p.stdout
        lines = run("verify").splitlines()
        require(lines == [f"{ident}: invariant_violation → invariant_holds" for ident in expected_ids],
                "unexpected set of executable pairs")
        require(bool(lines), "empty case inventory")
        (Path(folder) / "cases").mkdir()
        (Path(folder) / "schemas").mkdir()
        for variant, code, effects in (("broken", 10, 3), ("fixed", 0, 1)):
            r = json.loads(run("run", "BFA-001", variant, code=code))
            require(r["observed"]["first_scope_effects"] == effects, "unexpected effect count")
        run("--root", folder, "verify", code=30)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    record = inventory(args.first, args.second)
    smoke(args.executable.resolve(), record["case_ids"])
    record["checkout"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    record["scope"] = "development_preview_only"
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()
