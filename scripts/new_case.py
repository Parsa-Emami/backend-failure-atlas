"""Scaffold a draft without replacing existing paths."""
import argparse
import json
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def available_id(cases: Path) -> str:
    occupied = {path.name[:7].upper() for path in cases.glob("bfa-[0-9][0-9][0-9]-*")}
    for number in range(1, 1000):
        ident = f"BFA-{number:03d}"
        if ident not in occupied:
            return ident
    raise ValueError("No unused case ID in BFA-001 through BFA-999")


def scaffold(root: Path, ident: str, slug: str, title: str) -> Path:
    cases = root / "cases"
    if ident == "auto":
        ident = available_id(cases)
    if not re.fullmatch(r"BFA-(?!000)[0-9]{3}", ident):
        raise ValueError("Expected BFA-001 through BFA-999")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug) or not title.strip():
        raise ValueError("Expected a lower-case slug and nonempty title")
    if any(cases.glob(f"{ident.lower()}-*")):
        raise ValueError("Case ID already exists")
    template = json.loads((cases / "_template/case.yaml").read_text(encoding="utf-8"))
    template.update(id=ident, slug=slug, title=title.strip())
    destination = cases / f"{ident.lower()}-{slug}"
    with tempfile.TemporaryDirectory(dir=cases) as temp:
        candidate = Path(temp) / "case"
        candidate.mkdir()
        (candidate / "case.yaml").write_text(json.dumps(template, indent=2) + "\n", encoding="utf-8")
        candidate.rename(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id", help="BFA-001 through BFA-999 or auto for the first unused ID")
    parser.add_argument("slug")
    parser.add_argument("title")
    args = parser.parse_args()
    try:
        print(scaffold(ROOT, args.id, args.slug, args.title).relative_to(ROOT))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
